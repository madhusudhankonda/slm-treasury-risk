"""Validate a generated dataset: schema conformance, label consistency and leakage.

    python -m slmgen.validate --data data
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from . import schemas


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args(argv)
    root = Path(args.data)
    errors = 0
    for task, sch in schemas.ALL.items():
        v = Draft202012Validator(sch)
        inputs = {}
        for split in ("train", "val", "test"):
            path = root / task / f"{split}.jsonl"
            recs = [json.loads(line) for line in path.open()]
            dist = collections.Counter()
            for r in recs:
                for e in v.iter_errors(r["label"]):
                    errors += 1
                    if errors < 10:
                        print(f"SCHEMA {r['id']}: {e.message}")
                if json.loads(r["messages"][-1]["content"]) != r["label"]:
                    errors += 1
                    print(f"MISMATCH {r['id']}")
                inputs.setdefault(split, set()).add(r["messages"][1]["content"])
                lab = r["label"]
                key = (lab.get("message_type") or lab.get("event_type") or lab.get("route")
                       or lab.get("rag_status") or lab.get("overall_action"))
                dist[key] += 1
            print(f"{task:26s} {split:5s} n={len(recs):5d}  " +
                  ", ".join(f"{k}:{c}" for k, c in dist.most_common()))
        leak = len(inputs["train"] & inputs["test"]) + len(inputs["train"] & inputs["val"])
        if leak:
            errors += leak
            print(f"LEAK {task}: {leak} inputs shared between train and val/test")
    print("OK" if not errors else f"{errors} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
