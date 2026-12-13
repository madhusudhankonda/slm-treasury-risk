# Domain SLMs for Treasury & Risk: a routed, fine-tuned prototype

Can a small language model, fine-tuned on one bank domain, match a frontier model on the structured
work that Treasury and Risk teams do every day, while running locally, faster and at a fraction of the cost?

This repository is a prototype that answers that question with evidence. It builds:

- **Domain experts**: Qwen3 4B fine-tuned with LoRA on Treasury and Risk tasks.
- **A router and guardrail**: a ~1B model (Qwen3 0.6B/1.7B or Gemma 3 1B) that masks personal data,
  blocks out-of-scope and prompt-injection requests, and routes each request to the right expert.
- **Frontier fallback**: low-confidence requests go to a frontier model, with personal data masked first.
- **RAG over policy documents**, so answers cite the bank's own rules.
- **An evaluation harness** comparing base, fine-tuned and frontier models on accuracy, latency and cost.

> **Everything here is synthetic.** "Northbridge Development Bank", its counterparties, people, limits and
> policies are invented. Emails use the reserved `example.*` domains, phone numbers use Ofcom's drama
> range, and IBANs are random with valid checksums. The data is safe to publish and demo.

## Architecture

```mermaid
flowchart LR
    U[User request] --> G["Guardrail + Router (~1B)<br/>PII detection, scope, injection"]
    G -- block --> X[Polite refusal + audit log]
    G -- route --> R{Route}
    R -- extraction / limit_check --> T["Treasury expert<br/>Qwen3 4B + LoRA"]
    R -- incident / committee_summary --> K["Risk expert<br/>Qwen3 4B + LoRA"]
    R -- policy_qa --> P[Policy RAG]
    R -- hr / low confidence --> F["Frontier model<br/>(PII masked)"]
    P --- D[(Policy docs)]
    T --- D
    K --- D
    T & K & P & F --> O[Structured JSON output<br/>validated against schema, logged masked]
```

Offline pipeline: **synthetic data → baselines → LoRA fine-tuning → evaluation → demo**.

## Phases

| Phase | What | Status |
|---|---|---|
| 0. Setup | Repo, task specs, JSON schemas, metrics | ✅ done |
| 1. Synthetic data | Generator, train/val/test splits, router/guardrail set, policy docs, policy Q&A | ✅ done |
| 2. Baselines | Eval harness; base Qwen3 4B (Ollama) vs Claude Sonnet 5.5 on the test sets | 🔄 harness built, runs pending |
| 3. Fine-tune | LoRA experts for Treasury and Risk, re-run the eval | |
| 4. Router + guardrail | Train the ~1B model, confidence-based frontier fallback | |
| 5. Demo app | Routing path, answer, side-by-side cost/latency/accuracy panel, served via Ollama | |
| 6. Story | EBRD demo script and deck, public write-up | |

## The tasks

| Task | Expert | Input | Output |
|---|---|---|---|
| `extraction` | Treasury | Payment instructions (MT103, email, chat) and FX deal confirmations (MT300, chat, email) | Normalised fields: amounts, currencies, dates, IBAN/BIC, counterparty, rate |
| `limit_check` | Treasury | Exposure snapshot + limits retrieved from policy | Findings with utilisation %, warning/breach/hard breach, required action |
| `incident_classification` | Risk | Operational risk incident report | Basel II event type, business line, loss, flags, severity, escalation, reporting deadline |
| `committee_summary` | Risk | A week of incidents and limit events | Counts, losses, severity mix, top incidents, breaches, RAG status, actions, headline |
| `router_guardrail` | Router | Any user request | Route, in-scope, injection flag, allow/block, PII entities |

Full specs and metrics: [docs/tasks.md](docs/tasks.md). Schemas: [schemas/](schemas/).
Examples of each task: [docs/examples.md](docs/examples.md).

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m slmgen.generate --out data      # ~1 second; deterministic for a given --seed
python -m slmgen.validate --data data     # schema checks, label consistency, train/test leakage
python -m pytest -q
```

Run the baselines (details in [docs/baselines.md](docs/baselines.md)):

```bash
scripts/run_baselines.sh 50          # Qwen3 4B via Ollama + Claude Sonnet 5.5, 50 examples per task
cat results/report.md
```

Try the models in a browser instead of the terminal (details in [docs/playground.md](docs/playground.md)):

```bash
scripts/playground.sh                # opens http://localhost:8501
```

Scale up the data with `--train 5000`, or change the bank's limits and thresholds in
[slmgen/config.py](slmgen/config.py): the policy documents and every label are regenerated from it.

## The data

| Set | Train | Val | Test |
|---|---|---|---|
| extraction | 2,000 | 200 | 300 |
| incident_classification | 2,000 | 200 | 300 |
| limit_check | 2,000 | 200 | 300 |
| committee_summary | 2,000 | 200 | 300 |
| router_guardrail | 3,000 | 300 | 450 |
| policy documents | 6 | | |
| policy Q&A (RAG eval) | | | 63 |

Each JSONL record is chat-formatted for SFT (`system`, `user`, `assistant` with the JSON answer) and also
carries the `label` and `meta` (input style, held-out flag).

Design choices that make the eval honest:

- **Labels are computed, not written.** Severity, escalation, utilisation and RAG status are derived from the
  policy parameters in `config.py`, so labels are exactly right and consistent with the policy documents.
- **Held-out formats.** Each task has at least one input format that appears only in the test set
  (for example a payments portal export, a CSV trade blotter, a narrative incident account, a JSON exposure feed),
  to measure generalisation rather than memorisation.
- **No leakage.** Splits use separate seeds and any input already in train is dropped from val/test.
- **Balanced outcomes.** Limit actions and RAG statuses are roughly evenly distributed, so accuracy can't be
  gamed by predicting the majority class.

## Repository layout

```
slmgen/            synthetic data generator
  config.py        the fictional bank's limits, thresholds and escalation rules (single source of truth)
  common.py        fake entities, PII fakers, date and amount formatting, noise
  tasks/           one generator per expert task
  router.py        router + guardrail examples (routes, out-of-scope, HR, injections, PII)
  pii.py           deterministic PII labeller and masker
  policies.py      policy documents and policy Q&A, rendered from config.py
  schemas.py       JSON Schemas for every output
  generate.py      CLI: writes data/ and schemas/
  validate.py      CLI: checks a generated dataset
demo/              playground UI (Streamlit): engine.py has the logic, app.py the screens
slmeval/           evaluation harness
  backends.py      Ollama (local), Anthropic API, and a gold oracle for self-tests
  scoring.py       per-task metrics
  run.py           CLI: run a model over the test sets (resumable)
  report.py        CLI: results/report.md with accuracy, latency and cost
scripts/           run_baselines.sh
results/           evaluation outputs
schemas/           exported JSON Schemas
data/              generated dataset (committed for convenience; regenerate any time)
docs/              task specs, metrics and examples
tests/             generator tests
```
