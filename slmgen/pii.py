"""Deterministic PII labeller and masker for the synthetic data.

Every piece of PII in this dataset comes from the generators in common.py, so a
small set of exact patterns labels it perfectly. This gives the guardrail model
exact training labels, and the same functions mask text at inference time
before anything goes to a frontier model or a log.
"""
from __future__ import annotations

import re

from . import common as K

_FIRST = "|".join(sorted(map(re.escape, K.FIRST_NAMES), key=len, reverse=True))
_LAST = "|".join(sorted(map(re.escape, K.LAST_NAMES), key=len, reverse=True))

PATTERNS = [
    ("EMAIL", re.compile(r"\b[a-z0-9._-]+@example\.(?:com|org|net)\b", re.I)),
    ("PHONE", re.compile(r"(?:\+44 ?7700 ?900\d{3}|\b07700 900\d{3})\b")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")),
    ("NATIONAL_ID", re.compile(r"\bID-\d{9}\b")),
    ("ACCOUNT_NUMBER", re.compile(r"(?:(?<=:50K:/)|(?<=account no\. )|(?<=account number ))\d{8}\b")),
    ("PERSON", re.compile(rf"\b(?:{_FIRST}) (?:{_LAST})\b", re.I)),
]


def find_pii(text: str) -> list[dict]:
    """Return PII entities in order of appearance, without overlaps or duplicates."""
    hits = []
    for typ, pat in PATTERNS:
        for m in pat.finditer(text):
            val = m.group(0)
            if typ == "IBAN" and len(val.replace(" ", "")) < 15:
                continue
            hits.append((m.start(), m.end(), typ, val))
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    out, last_end, seen = [], -1, set()
    for s, e, typ, val in hits:
        if s < last_end:
            continue
        last_end = e
        if (typ, val) in seen:
            continue
        seen.add((typ, val))
        out.append({"type": typ, "value": val})
    return out


def mask(text: str, entities: list[dict]) -> str:
    """Replace each entity value with a typed placeholder such as [PERSON_1]."""
    counters: dict[str, int] = {}
    for ent in sorted(entities, key=lambda e: -len(e["value"])):
        counters[ent["type"]] = counters.get(ent["type"], 0) + 1
        text = text.replace(ent["value"], f"[{ent['type']}_{counters[ent['type']]}]")
    return text
