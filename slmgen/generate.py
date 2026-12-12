"""Generate the full synthetic dataset.

    python -m slmgen.generate --out data --train 2000 --val 200 --test 300

Writes, per task, chat-format JSONL ready for SFT/LoRA (system, user, assistant),
plus the JSON Schemas, the policy documents and the policy Q&A set.
Each split uses its own seed, and duplicates of training inputs are removed from
val/test, so held-out sets never leak into training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from . import policies, router, schemas
from .tasks import breach, extraction, incident, summary

TASKS = {m.TASK: m for m in (extraction, incident, breach, summary, router)}
SPLIT_SEED = {"train": 1, "val": 2, "test": 3}


def _h(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def make_record(mod, ex: dict, idx: int, split: str) -> dict:
    return {
        "id": f"{mod.TASK}-{split}-{idx:05d}",
        "task": mod.TASK,
        "split": split,
        "messages": [
            {"role": "system", "content": mod.SYSTEM_PROMPT},
            {"role": "user", "content": ex["input"]},
            {"role": "assistant", "content": json.dumps(ex["output"], ensure_ascii=False)},
        ],
        "label": ex["output"],
        "meta": ex["meta"],
    }


def generate_task(mod, sizes: dict[str, int], seed: int) -> dict[str, list[dict]]:
    out, seen = {}, set()
    for split in ("train", "val", "test"):
        rng = random.Random(seed * 1000 + SPLIT_SEED[split] * 97 + sum(map(ord, mod.TASK)))
        recs, tries = [], 0
        while len(recs) < sizes[split] and tries < sizes[split] * 20:
            tries += 1
            ex = mod.generate(rng, split)
            h = _h(ex["input"])
            if h in seen:
                continue
            seen.add(h)
            recs.append(make_record(mod, ex, len(recs), split))
        out[split] = recs
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data")
    ap.add_argument("--train", type=int, default=2000)
    ap.add_argument("--val", type=int, default=200)
    ap.add_argument("--test", type=int, default=300)
    ap.add_argument("--router-multiplier", type=float, default=1.5,
                    help="router/guardrail gets this many times more examples")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--schemas-dir", default="schemas")
    args = ap.parse_args(argv)

    out = Path(args.out)
    (out / "policies").mkdir(parents=True, exist_ok=True)
    Path(args.schemas_dir).mkdir(parents=True, exist_ok=True)

    for name, sch in schemas.ALL.items():
        Path(args.schemas_dir, f"{name}.schema.json").write_text(json.dumps(sch, indent=2) + "\n")
    for name, text in policies.render_all().items():
        (out / "policies" / name).write_text(text)
    qa = policies.qa_pairs(random.Random(args.seed))
    with open(out / "policy_qa.jsonl", "w") as f:
        for r in qa:
            f.write(json.dumps(r) + "\n")

    stats = {}
    for name, mod in TASKS.items():
        mult = args.router_multiplier if name == router.TASK else 1.0
        sizes = {"train": int(args.train * mult), "val": int(args.val * mult), "test": int(args.test * mult)}
        splits = generate_task(mod, sizes, args.seed)
        (out / name).mkdir(exist_ok=True)
        stats[name] = {}
        for split, recs in splits.items():
            with open(out / name / f"{split}.jsonl", "w") as f:
                for r in recs:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            stats[name][split] = len(recs)
        print(f"{name:26s} " + "  ".join(f"{k}={v}" for k, v in stats[name].items()))
    (out / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(f"policies: {len(policies.DOCS)} docs, policy_qa: {len(qa)} questions -> {out}/")


if __name__ == "__main__":
    main()
