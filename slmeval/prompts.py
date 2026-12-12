"""Prompts used for evaluation.

Baselines (base models, frontier) get the task's system prompt plus the JSON Schema,
since they have never seen our output format. Fine-tuned models are evaluated with the
plain system prompt they were trained on (use --no-schema).
"""
from __future__ import annotations

import json

from slmgen import schemas
from slmgen.generate import TASKS


def system_prompt(task: str, with_schema: bool = True) -> str:
    base = TASKS[task].SYSTEM_PROMPT
    if not with_schema:
        return base
    return (base + "\n\nThe JSON object must validate against this JSON Schema:\n"
            + json.dumps(schemas.ALL[task], separators=(",", ":"))
            + "\n\nRespond with the JSON object only: no prose, no markdown code fences.")
