#!/usr/bin/env bash
# Launch the SLM playground in your browser.
# Usage: scripts/playground.sh            (Ollama must be running; set ANTHROPIC_API_KEY to add Sonnet)
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -c "import streamlit, anthropic, jsonschema, pandas" 2>/dev/null || pip install -q -r requirements.txt

exec streamlit run demo/app.py --server.headless false --browser.gatherUsageStats false "$@"
