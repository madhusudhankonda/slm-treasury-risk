"""Task 3: limit and policy breach flagging from an exposure snapshot."""
from __future__ import annotations

import random

from .. import common as K
from .. import config as C

TASK = "limit_check"
EXPERT = "treasury"

SYSTEM_PROMPT = (
    "You are the Treasury limit monitoring model of Northbridge Development Bank. "
    "You are given an exposure snapshot and the relevant limits from the Treasury Limits Policy. "
    "Return ONLY a JSON object matching the limit check schema.\n"
    "Rules:\n"
    "- For each line, utilisation_pct = exposure / limit * 100, rounded to 1 decimal.\n"
    "- Report only lines at or above 90%: status 'warning' from 90% to 100% inclusive, 'breach' above 100% "
    "and below 120%, 'hard_breach' from 120%. Lines below 90% are not listed.\n"
    "- findings are sorted by utilisation, highest first. lines_checked is the number of lines in the snapshot.\n"
    "- breach_detected is true if any finding is a breach or hard_breach (warnings alone are false).\n"
    "- overall_action follows the most severe finding: hard_breach -> escalate_to_cro; breach -> "
    "notify_head_of_treasury; warning -> monitor; no findings -> none."
)

LIMIT_TYPES = ["counterparty_credit", "country", "fx_net_open_position", "settlement"]
HELDOUT_STYLES = {"json_feed"}
STYLES = ["table", "csv", "prose", "json_feed"]


def _status(util: float) -> str:
    if util >= C.HARD_BREACH_PCT:
        return "hard_breach"
    if util > C.BREACH_PCT:
        return "breach"
    if util >= C.WARNING_PCT:
        return "warning"
    return "ok"


# Utilisation ranges for each status; "near" lines sit just under the warning level.
UTIL_RANGES = {"ok": (10, 85), "near": (85, 89.8), "warning": (90, 100), "breach": (100.6, 119.4),
               "hard_breach": (120.1, 165)}
LEVELS = ["ok", "warning", "breach", "hard_breach"]


def _plan_statuses(rng, n: int) -> list[str]:
    """Pick the worst status first (balanced), then fill the other lines at or below it."""
    worst = rng.choice(LEVELS)
    k = 1 if worst == "ok" else rng.choice([1, 1, 1, 2, 2, 3])
    below = LEVELS[:LEVELS.index(worst) + 1]
    statuses = [worst] * min(k, n) if worst != "ok" else []
    while len(statuses) < n:
        st = rng.choice(below[:-1] or ["ok"]) if rng.random() < 0.4 else "ok"
        statuses.append("near" if st == "ok" and rng.random() < 0.15 else st)
    rng.shuffle(statuses)
    return statuses


def _line(rng, lt, status):
    if lt == "counterparty_credit":
        name, _, _, grade = rng.choice(K.COUNTERPARTIES)
        limit = C.CPTY_LIMITS_BY_RATING[grade]
        entity, note = name, f"rating {grade}"
    elif lt == "settlement":
        name, _, _, grade = rng.choice(K.COUNTERPARTIES)
        limit = C.SETTLEMENT_LIMITS_BY_RATING[grade]
        entity, note = name, f"rating {grade}"
    elif lt == "country":
        entity = rng.choice(list(C.COUNTRY_LIMITS))
        limit, note = C.COUNTRY_LIMITS[entity], ""
    else:
        entity = rng.choice(list(C.FX_NOP_LIMITS))
        limit, note = C.FX_NOP_LIMITS[entity], "net open position, EUR eq."
    exposure = float(round(limit * rng.uniform(*UTIL_RANGES[status]) / 100, -3))
    return {"limit_type": lt, "entity": entity, "limit_eur": float(limit), "exposure_eur": exposure, "note": note}


def generate(rng: random.Random, split: str) -> dict:
    n = rng.randint(3, 9)
    plan = _plan_statuses(rng, n)
    rows, seen = [], set()
    while len(rows) < n:
        r = _line(rng, rng.choice(LIMIT_TYPES), plan[len(rows)])
        key = (r["limit_type"], r["entity"])
        if key not in seen:
            seen.add(key)
            rows.append(r)
    asof = K.rand_date(rng)
    style_pool = [s for s in STYLES if split == "test" or s not in HELDOUT_STYLES]
    style = rng.choice(style_pool)

    # Limits context, as the RAG step would retrieve it from the policy.
    ctx = ["Relevant limits (Treasury Limits Policy, section 3):"]
    for r in rows:
        ctx.append(f"- {r['limit_type']} / {r['entity']}{' (' + r['note'] + ')' if r['note'] else ''}: "
                   f"limit EUR {r['limit_eur']:,.0f}")
    ctx_txt = "\n".join(ctx)

    if style == "table":
        body = ["| limit_type | entity | exposure_eur |", "|---|---|---|"]
        body += [f"| {r['limit_type']} | {r['entity']} | {r['exposure_eur']:,.0f} |" for r in rows]
        snap = "\n".join(body)
    elif style == "csv":
        snap = "limit_type,entity,exposure_eur\n" + "\n".join(
            f"{r['limit_type']},\"{r['entity']}\",{r['exposure_eur']:.0f}" for r in rows)
    elif style == "prose":
        snap = " ".join(
            f"{r['limit_type'].replace('_', ' ')} exposure to {r['entity']} stands at "
            f"{K.fmt_amount(rng, r['exposure_eur'], rng.choice(['comma', 'mio']))} EUR." for r in rows)
    else:
        import json
        snap = json.dumps([{"type": r["limit_type"], "name": r["entity"], "exp": r["exposure_eur"]} for r in rows])
    text = f"Exposure snapshot as of {K.fmt_date(rng, asof, 'iso')}:\n{snap}\n\n{ctx_txt}"

    findings = []
    for r in rows:
        util = round(r["exposure_eur"] / r["limit_eur"] * 100, 1)
        status = _status(util)
        if status != "ok":
            findings.append({
                "limit_type": r["limit_type"], "entity": r["entity"],
                "limit_eur": r["limit_eur"], "exposure_eur": r["exposure_eur"],
                "utilisation_pct": util, "status": status,
            })
    findings.sort(key=lambda x: -x["utilisation_pct"])
    rank = {"warning": 1, "breach": 2, "hard_breach": 3}
    worst = max((f["status"] for f in findings), key=lambda s: rank[s], default=None)
    action = {None: "none", "warning": "monitor", "breach": "notify_head_of_treasury",
              "hard_breach": "escalate_to_cro"}[worst]
    out = {
        "as_of": asof.isoformat(),
        "lines_checked": len(rows),
        "breach_detected": any(f["status"] in ("breach", "hard_breach") for f in findings),
        "findings": findings,
        "overall_action": action,
    }
    return {"input": text, "output": out, "meta": {"style": style, "heldout_style": style in HELDOUT_STYLES}}
