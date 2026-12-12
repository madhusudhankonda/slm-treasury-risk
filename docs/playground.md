# Playground UI

A local web app for trying the tasks by hand, without the terminal. It is the seed of the Phase 5 demo.

```bash
scripts/playground.sh
```

The first run creates `.venv` if there isn't one and installs `requirements.txt`. Then the app opens at
<http://localhost:8501>. Stop it with Ctrl+C.

**Before you start:** the Ollama app should be running with `qwen3:4b` pulled (`ollama pull qwen3:4b`).
To compare with Claude, launch with your key set:

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # or `ant auth login`
scripts/playground.sh
```

## What's in it

| Tab | What you can do |
|---|---|
| 🧪 Try a task | Pick a task, then a test example (by number or 🎲 random) or type your own text. Choose one or more models in the sidebar and press Run. Each model's answer appears side by side, with a field-by-field comparison to the correct answer, the task score, schema validity, latency, tokens and (for Claude) cost. |
| 📊 Baseline report | The numbers from `results/` (same as `results/report.md`): scores per task, JSON validity, latency, cost per 1,000 requests, with per-task detail. |
| 🔍 Browse eval answers | Every answer from a past eval run. Filter to the imperfect ones, click a row, and see what the model got wrong. |

The sidebar lists every model Ollama has pulled, so fine-tuned experts appear there as soon as they are
imported into Ollama (Phase 3). "Constrained JSON" makes Ollama force schema-shaped output, as in the
`_constrained` baseline run.

The playground uses exactly the prompts and scoring of `slmeval`, so a score here matches the score the same
example gets in an eval run.

## Code layout

- `demo/engine.py`: models, examples, running and scoring one input, reading results. No UI code, so the
  Phase 5 router → expert flow can reuse it.
- `demo/app.py`: the Streamlit screens.

Settings: `OLLAMA_HOST_URL` points at another Ollama server (for example a cloud GPU box), default
`http://localhost:11434`.
