"""Summarise every run in results/ into results/report.md and results/report.json.

    python -m slmeval.report
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

# USD per million tokens: (input, output, cache read, cache write 5m). Source: Anthropic pricing, Dec 2026.
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}
TASK_ORDER = ["extraction", "limit_check", "incident_classification", "committee_summary", "router_guardrail"]
HEADLINE = {  # extra metrics shown per task besides score
    "extraction": ["all_fields_correct"],
    "limit_check": ["breach_recall", "action_acc"],
    "incident_classification": ["event_type_acc", "severity_acc", "under_severity"],
    "committee_summary": ["rag_status_acc", "top_incidents_acc", "actions_acc"],
    "router_guardrail": ["route_acc", "pii_recall", "injection_acc"],
}


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else 0.0


def cost_usd(model: str, rows: list[dict]) -> float | None:
    if model not in PRICES:
        return None
    pin, pout, pread, pwrite = PRICES[model]
    tot = 0.0
    for r in rows:
        ex = r.get("extra") or {}
        uncached = ex.get("uncached_in", r["input_tokens"])
        tot += (uncached * pin + ex.get("cache_read", 0) * pread + ex.get("cache_write", 0) * pwrite
                + r["output_tokens"] * pout) / 1e6
    return tot


def summarise(run_dir: Path) -> dict:
    meta = json.loads((run_dir / "run.json").read_text())
    meta.setdefault("spec", "v0")  # runs made before spec versioning (git tag baseline-v0)
    tasks = {}
    for task in TASK_ORDER:
        p = run_dir / f"{task}.jsonl"
        if not p.exists():
            continue
        rows = [json.loads(line) for line in p.open()]
        if not rows:
            continue
        keys = rows[0]["scores"].keys()
        means = {k: statistics.mean(r["scores"][k] for r in rows) for k in keys}
        ho = [r["scores"]["score"] for r in rows if r["heldout_style"]]
        lat = [r["latency_s"] for r in rows if not r["error"]]
        c = cost_usd(meta["model"], rows)
        tasks[task] = {
            "n": len(rows), "errors": sum(1 for r in rows if r["error"]), **means,
            "heldout_score": statistics.mean(ho) if ho else None, "heldout_n": len(ho),
            "latency_p50_s": pct(lat, 0.5), "latency_p95_s": pct(lat, 0.95),
            "avg_input_tokens": statistics.mean(r["input_tokens"] for r in rows),
            "avg_output_tokens": statistics.mean(r["output_tokens"] for r in rows),
            "cost_per_1k_usd": (c / len(rows) * 1000) if c is not None else None,
        }
    return {"name": run_dir.name, "spec": meta["spec"], "meta": meta, "tasks": tasks}


def fmt(x, kind="pct"):
    if x is None:
        return "–"
    return {"pct": f"{x * 100:.1f}", "s": f"{x:.2f}s", "usd": f"${x:.2f}", "int": f"{x:,.0f}"}[kind]


def render(runs: list[dict]) -> str:
    out = ["# Baseline results\n",
           "Scores are percentages on the held-out test set. `score` is each task's headline metric "
           "(see docs/tasks.md). Cost is per 1,000 requests at list API prices; local models show "
           "no marginal API cost. `spec` is the version of the task instructions the run used: v0 is the "
           "first baseline (git tag `baseline-v0`), v1 states every policy rule explicitly.\n"]
    out.append("## Headline\n")
    out.append("| Run | spec | " + " | ".join(TASK_ORDER) + " | mean | JSON valid | p50 latency | $/1k req |")
    out.append("|---|---|" + "---|" * (len(TASK_ORDER) + 4))
    for r in runs:
        t = r["tasks"]
        scores = [t[k]["score"] for k in TASK_ORDER if k in t]
        valid = [t[k]["schema_valid"] for k in TASK_ORDER if k in t]
        lat = [t[k]["latency_p50_s"] for k in TASK_ORDER if k in t]
        costs = [t[k]["cost_per_1k_usd"] for k in TASK_ORDER if k in t and t[k]["cost_per_1k_usd"] is not None]
        out.append(f"| {r['name']} | {r['spec']} | " + " | ".join(fmt(t[k]["score"]) if k in t else "–" for k in TASK_ORDER)
                   + f" | **{fmt(statistics.mean(scores)) if scores else '–'}** | {fmt(statistics.mean(valid)) if valid else '–'}"
                   + f" | {fmt(statistics.median(lat), 's') if lat else '–'}"
                   + f" | {fmt(statistics.mean(costs), 'usd') if costs else '$0 (local)'} |")
    for task in TASK_ORDER:
        rows = [r for r in runs if task in r["tasks"]]
        if not rows:
            continue
        cols = ["score"] + HEADLINE[task] + ["schema_valid", "heldout_score"]
        out.append(f"\n## {task}\n")
        out.append("| Run | n | " + " | ".join(cols) + " | p50 | p95 | in tok | out tok | $/1k |")
        out.append("|---|---|" + "---|" * (len(cols) + 5))
        for r in rows:
            t = r["tasks"][task]
            out.append(f"| {r['name']} | {t['n']} | " + " | ".join(fmt(t.get(c)) for c in cols)
                       + f" | {fmt(t['latency_p50_s'], 's')} | {fmt(t['latency_p95_s'], 's')}"
                       + f" | {fmt(t['avg_input_tokens'], 'int')} | {fmt(t['avg_output_tokens'], 'int')}"
                       + f" | {fmt(t['cost_per_1k_usd'], 'usd')} |")
    out.append("\n`under_severity` is an error rate (lower is better). `heldout_score` covers only input formats "
               "never seen in training data.\n")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--include-gold", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.results)
    runs = [summarise(d) for d in sorted(root.iterdir()) if (d / "run.json").exists()
            and (args.include_gold or not d.name.startswith("gold"))]
    runs.sort(key=lambda r: (r["spec"], r["name"]))
    (root / "report.json").write_text(json.dumps(runs, indent=2) + "\n")
    (root / "report.md").write_text(render(runs))
    print(render(runs))


if __name__ == "__main__":
    main()
