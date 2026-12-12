#!/usr/bin/env bash
# Phase 2 baselines: base Qwen3 4B (local, Ollama) vs Claude Sonnet 5.5 (API).
# Usage: scripts/run_baselines.sh [examples-per-task]   (default 50; 0 = full test sets)
set -euo pipefail
N="${1:-50}"
cd "$(dirname "$0")/.."

python -m slmgen.validate --data data > /dev/null && echo "dataset OK"

if command -v ollama > /dev/null; then
  ollama pull qwen3:4b
  python -m slmeval.run --backend ollama --model qwen3:4b --n "$N"
  python -m slmeval.run --backend ollama --model qwen3:4b --n "$N" --constrained
else
  echo "ollama not found: skipping the local model (install from https://ollama.com)"
fi

if [ -n "${ANTHROPIC_API_KEY:-}" ] || ant auth status > /dev/null 2>&1; then
  python -m slmeval.run --backend anthropic --model claude-sonnet-5-5 --effort medium --n "$N"
else
  echo "no Anthropic credentials: skipping Sonnet (run: ant auth login   # or set ANTHROPIC_API_KEY)"
fi

python -m slmeval.report
