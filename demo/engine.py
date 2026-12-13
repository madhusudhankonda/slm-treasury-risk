"""Everything the playground does, with no UI code: models, examples, one run, comparisons, past results.

Kept separate from the Streamlit layer so the Phase 5 demo (router -> expert flow) and tests can reuse it.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.request
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from slmeval import backends, prompts, scoring
from slmeval.report import PRICES, TASK_ORDER, summarise
from slmgen import schemas

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
OLLAMA_HOST = os.environ.get("OLLAMA_HOST_URL", "http://localhost:11434")
FRONTIER_MODELS = ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"]
# Fine-tuned experts are served by Ollama under names starting with this prefix (e.g. ndb-risk-qwen3-4b).
# They were trained without the JSON Schema in the prompt, so they are prompted the same way.
FINETUNED_PREFIX = "ndb-"

TASKS = {
    "router_guardrail": ("Router / guardrail", "Router (~1B)",
                         "Decides where a request goes, blocks out-of-scope and prompt-injection requests, "
                         "and lists personal data to mask."),
    "extraction": ("Payment & FX extraction", "Treasury expert",
                   "Turns a payment instruction or FX deal confirmation into normalised fields."),
    "limit_check": ("Limit check", "Treasury expert",
                    "Compares an exposure snapshot with policy limits: utilisation, warnings, breaches, action."),
    "incident_classification": ("Incident classification", "Risk expert",
                                "Classifies an operational risk incident: Basel event type, severity, escalation."),
    "committee_summary": ("Committee summary", "Risk expert",
                          "Summarises a week of incidents and limit events for the risk committee."),
}
assert set(TASKS) == set(TASK_ORDER)


# ------------------------------------------------------------------ models
@dataclass(frozen=True)
class ModelSpec:
    backend: str  # "ollama" | "anthropic"
    model: str
    constrained: bool = False

    @property
    def finetuned(self) -> bool:
        return self.backend == "ollama" and self.model.startswith(FINETUNED_PREFIX)

    @property
    def label(self) -> str:
        return self.model + (" (fine-tuned)" if self.finetuned else "") + (" (constrained)" if self.constrained else "")

    def make(self):
        if self.backend == "ollama":
            return backends.OllamaBackend(self.model, host=OLLAMA_HOST, constrained=self.constrained)
        return backends.AnthropicBackend(self.model)


def ollama_models(host: str = OLLAMA_HOST) -> list[str] | None:
    """Models pulled into the local Ollama server, or None when Ollama isn't reachable."""
    try:
        with urllib.request.urlopen(f"{host}/api/tags", timeout=2) as r:
            return sorted(m["name"] for m in json.loads(r.read()).get("models", []))
    except Exception:  # noqa: BLE001
        return None


def anthropic_ready() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    if shutil.which("ant"):
        try:
            return subprocess.run(["ant", "auth", "status"], capture_output=True, timeout=5).returncode == 0
        except Exception:  # noqa: BLE001
            return False
    return False


# ------------------------------------------------------------------ examples
@lru_cache(maxsize=None)
def examples(task: str, split: str = "test") -> list[dict]:
    with (DATA / task / f"{split}.jsonl").open() as f:
        return [json.loads(line) for line in f]


def example_input(rec: dict) -> str:
    return rec["messages"][1]["content"]


# ------------------------------------------------------------------ one run
@dataclass
class Result:
    model: str
    raw: str
    pred: object
    latency_s: float
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    schema_errors: list[str] = field(default_factory=list)
    scores: dict | None = None
    cost_usd: float | None = None


def schema_errors(task: str, pred) -> list[str]:
    if not isinstance(pred, dict):
        return ["not a JSON object"]
    v = Draft202012Validator(schemas.ALL[task])
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in v.iter_errors(pred)][:10]


def _cost(model: str, c) -> float | None:
    if model not in PRICES:
        return None
    pin, pout, pread, pwrite = PRICES[model]
    ex = c.extra or {}
    return (ex.get("uncached_in", c.input_tokens) * pin + ex.get("cache_read", 0) * pread
            + ex.get("cache_write", 0) * pwrite + c.output_tokens * pout) / 1e6


def run(task: str, text: str, spec: ModelSpec, gold: dict | None = None) -> Result:
    """Send one input to one model with the same prompt the baselines use, and score it if a gold label exists."""
    c = spec.make().complete(prompts.system_prompt(task, with_schema=not spec.finetuned), text, schemas.ALL[task])
    pred = scoring.parse_json(c.text)
    return Result(
        model=spec.label, raw=c.text, pred=pred, latency_s=c.latency_s,
        input_tokens=c.input_tokens, output_tokens=c.output_tokens, error=c.error,
        schema_errors=schema_errors(task, pred),
        scores=scoring.score(task, c.text, gold) if gold is not None else None,
        cost_usd=_cost(spec.model, c),
    )


def field_diff(pred, gold: dict) -> list[dict]:
    """Top-level field-by-field comparison of a prediction with the gold label."""
    pred = pred if isinstance(pred, dict) else {}
    rows = []
    for k in list(gold) + [k for k in pred if k not in gold]:
        g, p = gold.get(k, "—"), pred.get(k, "—")
        if k not in gold:
            ok = None  # extra field
        elif isinstance(g, (dict, list)) or isinstance(p, (dict, list)):
            ok = p == g
        else:
            ok = scoring._eq(p, g, rel=1e-4)  # noqa: SLF001 - same equality the scorer uses
        rows.append({"field": k, "expected": _short(g), "model": _short(p),
                     "match": "✅" if ok else ("➕ extra" if ok is None else "❌")})
    return rows


def _short(v, n: int = 160) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[: n - 1] + "…"


# ------------------------------------------------------------------ past eval runs
def runs(results: Path = RESULTS) -> list[dict]:
    """Summaries of every run in results/ (same numbers as slmeval.report)."""
    if not results.exists():
        return []
    return [summarise(d) for d in sorted(results.iterdir())
            if (d / "run.json").exists() and not d.name.startswith("gold")]


def run_rows(run_name: str, task: str, results: Path = RESULTS) -> list[dict]:
    p = results / run_name / f"{task}.jsonl"
    if not p.exists():
        return []
    with p.open() as f:
        return [json.loads(line) for line in f]


def example_by_id(task: str, ex_id: str) -> dict | None:
    split = ex_id.split("-")[-2]
    return next((r for r in examples(task, split) if r["id"] == ex_id), None)
