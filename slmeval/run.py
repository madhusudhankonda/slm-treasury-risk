"""Run a model over the test sets and score it.

    # local base model via Ollama
    python -m slmeval.run --backend ollama --model qwen3:4b --n 50
    # frontier baseline
    python -m slmeval.run --backend anthropic --model claude-sonnet-5-5 --n 50
    # harness self-test (no model needed)
    python -m slmeval.run --backend gold --n 20

Results go to results/<run-name>/<task>.jsonl and are resumable: re-running skips
examples already scored. Summarise with `python -m slmeval.report`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from slmgen import config, schemas

from . import backends, prompts, scoring

ALL_TASKS = ["extraction", "limit_check", "incident_classification", "committee_summary", "router_guardrail"]


def load_test(data: Path, task: str, n: int | None, split: str) -> list[dict]:
    recs = [json.loads(line) for line in (data / task / f"{split}.jsonl").open()]
    return recs[:n] if n else recs


def make_backend(args):
    if args.backend == "ollama":
        return backends.OllamaBackend(args.model, host=args.host, constrained=args.constrained)
    if args.backend == "anthropic":
        return backends.AnthropicBackend(args.model, effort=args.effort)
    return backends.GoldBackend(corrupt=args.corrupt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["ollama", "anthropic", "gold"], required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--tasks", nargs="+", default=ALL_TASKS, choices=ALL_TASKS)
    ap.add_argument("--n", type=int, default=50, help="examples per task (0 = whole test set)")
    ap.add_argument("--split", default="test")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--name", default=None, help="run name (default derived from backend/model)")
    ap.add_argument("--no-schema", action="store_true", help="omit the JSON Schema from the prompt (fine-tuned models)")
    ap.add_argument("--constrained", action="store_true", help="ollama: force schema-shaped output")
    ap.add_argument("--effort", default="medium", help="anthropic: low|medium|high|xhigh|max")
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--retry-errors", action="store_true",
                    help="re-run examples that failed with a backend error (HTTP 500, timeout) instead of skipping them")
    ap.add_argument("--corrupt", type=float, default=0.0, help="gold: fraction of replies to corrupt")
    args = ap.parse_args(argv)

    model_label = args.model or args.backend
    name = args.name or "_".join(filter(None, [
        args.backend, model_label.replace(":", "-").replace("/", "-"),
        f"effort-{args.effort}" if args.backend == "anthropic" else None,
        "constrained" if args.constrained else None, "noschema" if args.no_schema else None,
        f"spec-{config.SPEC_VERSION}"]))
    outdir = Path(args.out) / name
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "run.json").write_text(json.dumps({
        "backend": args.backend, "model": model_label, "effort": args.effort if args.backend == "anthropic" else None,
        "constrained": args.constrained, "schema_in_prompt": not args.no_schema, "split": args.split,
        "spec": config.SPEC_VERSION,
    }, indent=2) + "\n")
    workers = args.workers or (4 if args.backend == "anthropic" else 1)
    backend = make_backend(args)

    for task in args.tasks:
        path = outdir / f"{task}.jsonl"
        done = set()
        if path.exists():
            rows = [json.loads(line) for line in path.open()]
            if args.retry_errors and any(r["error"] for r in rows):
                rows = [r for r in rows if not r["error"]]
                path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            done = {r["id"] for r in rows}
        todo = [r for r in load_test(Path(args.data), task, args.n or None, args.split) if r["id"] not in done]
        sys_prompt = prompts.system_prompt(task, with_schema=not args.no_schema)
        print(f"[{name}] {task}: {len(done)} done, {len(todo)} to run", flush=True)

        def one(rec):
            if isinstance(backend, backends.GoldBackend):
                backend.gold = rec["label"]
            c = backend.complete(sys_prompt, rec["messages"][1]["content"], schemas.ALL[task])
            return rec, c

        t0 = time.time()
        with path.open("a") as f, ThreadPoolExecutor(max_workers=workers) as pool:
            for i, (rec, c) in enumerate(pool.map(one, todo), 1):
                s = scoring.score(task, c.text, rec["label"])
                f.write(json.dumps({
                    "id": rec["id"], "task": task, "style": rec["meta"]["style"],
                    "heldout_style": rec["meta"]["heldout_style"], "output": c.text, "error": c.error,
                    "latency_s": round(c.latency_s, 3), "input_tokens": c.input_tokens,
                    "output_tokens": c.output_tokens, "extra": c.extra, "scores": s,
                }) + "\n")
                f.flush()
                if i % 10 == 0 or i == len(todo):
                    print(f"  {i}/{len(todo)}  {(time.time() - t0) / i:.1f}s/example", flush=True)


if __name__ == "__main__":
    main()
