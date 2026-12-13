# Phase 2: baselines

Before fine-tuning we measure where we start:

| Run | What it tells us |
|---|---|
| `ollama_qwen3-4b` | Base Qwen3 4B, zero-shot, schema in the prompt, JSON mode. The "before" for fine-tuning. |
| `ollama_qwen3-4b_constrained` | Same, but Ollama forces schema-shaped output. Shows how much is formatting vs understanding. |
| `anthropic_claude-sonnet-5-5_effort-medium` | The frontier reference we aim to match. |

Qwen3 runs with thinking off (`think: false`) and temperature 0: the fast mode a production
service would use. Sonnet runs with its default adaptive thinking at `medium` effort and prompt caching on the
system prompt.

## Run it on a laptop

```bash
git clone https://github.com/madhusudhankonda/slm-treasury-risk && cd slm-treasury-risk
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
# Ollama: https://ollama.com/download, then `ollama serve` if it isn't running already
ant auth login        # or: export ANTHROPIC_API_KEY=...
scripts/run_baselines.sh 50   # 50 examples per task; 0 = the full test sets
```

Results land in `results/` and `results/report.md`. Runs are resumable: re-running skips finished examples,
so you can start with `--n 20` and grow it.

**Time and cost.** On Apple Silicon or a laptop GPU, Qwen3 4B takes roughly 3 to 15 seconds per example
(longer for the committee summary), so 50 per task is about 30 to 60 minutes per local run. Sonnet at 50 per task is
250 requests, roughly $2 to $3 at list prices.

## Moving to a cloud GPU later

The same commands work against any Ollama host (`--host http://gpu-box:11434`). Fine-tuning (Phase 3) is where a
GPU matters: LoRA on a 4B model needs about 16 to 24 GB of VRAM and a few hours on a single cloud GPU.

## Spec versions: keeping the "before" picture

The task instructions are versioned (`SPEC_VERSION` in `slmgen/config.py`) and every run records the version it used.
Nothing is overwritten: each run has its own folder in `results/`, and the report shows a `spec` column.

| Spec | What changed | Where to find it |
|---|---|---|
| v0 | First baseline. Prompts named the policy but left some rules implicit (incident client impact, summary actions, limit action mapping). | git tag `baseline-v0`; runs without a `spec-` suffix in `results/` |
| v1 | Every rule the labels depend on is written into the prompt. Inputs and labels are identical to v0; only the system prompts changed. | runs ending `_spec-v1` |

The story for the demo and write-up has three steps, all on the same test examples:

1. **v0 baselines**: what models do out of the box with loosely written instructions.
2. **v1 baselines**: how much precise specifications help on their own (base Qwen3 4B and Sonnet).
3. **v1 fine-tuned**: what LoRA fine-tuning adds on top, compared like for like with v1 base Qwen and Sonnet.

Fine-tuned experts are served from Ollama under names starting with `ndb-` (for example `ndb-risk-qwen3-4b`).
The playground recognises that prefix, prompts them without the JSON Schema (as they were trained), and shows them
next to base Qwen and Sonnet with the correct answer alongside.
