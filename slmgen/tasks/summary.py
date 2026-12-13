"""Task 4: weekly Risk Committee summary from a list of incidents and limit events."""
from __future__ import annotations

import datetime as dt
import random

from .. import common as K
from .. import config as C

TASK = "committee_summary"
EXPERT = "risk"

SYSTEM_PROMPT = (
    "You are the Risk Committee reporting model of Northbridge Development Bank. "
    "Summarise the week's operational risk incidents (INC-...) and treasury limit events (LIM-...). "
    "Return ONLY a JSON object matching the committee summary schema.\n"
    "Rules:\n"
    "- period_start and period_end: the dates in the header. incident_count, open_incidents, "
    "incidents_by_severity and total_estimated_loss_eur count incidents only (not limit events).\n"
    "- top_incidents: the IDs of up to 3 incidents, highest severity first, then highest loss, then lowest ID.\n"
    "- limit_breaches: the IDs of limit events with status breach or hard_breach (not warnings), highest "
    "utilisation first.\n"
    "- rag_status: red if any critical incident or any hard breach; amber if any high incident or any breach; "
    "otherwise green.\n"
    "- actions: one entry per item that needs one, using the item's own ID: an OPEN high incident -> "
    "escalate_to_cro; an OPEN critical incident -> escalate_to_executive_committee; a breach -> "
    "notify_head_of_treasury; a hard_breach -> escalate_to_cro. Closed incidents, low/medium incidents "
    "and warnings need no action.\n"
    "- headline: one sentence for the committee that states the RAG status and the most important item."
)

STYLES = ["bullets", "table", "notes"]
HELDOUT_STYLES = {"notes"}
SHORT_DESC = {
    "internal_fraud": ["unauthorised trading concealed by fictitious bookings", "four-eyes bypass on a payment",
                       "misappropriation from suspense account"],
    "external_fraud": ["payment diverted by business email compromise", "forged trade documents",
                       "fake supplier invoice paid"],
    "employment_practices": ["workplace injury claim", "unfair dismissal claim"],
    "clients_products_business_practices": ["hedging product mis-selling complaint", "incomplete KYC file",
                                            "sanctions screening alert cleared in error"],
    "damage_physical_assets": ["office flooding", "server room fire damage"],
    "business_disruption_systems": ["payments gateway outage", "TMS end-of-day failure", "ransomware infection"],
    "execution_delivery_process": ["wrong value date keyed on FX deal", "duplicate payment",
                                   "failed settlements from stale SSIs", "late regulatory report"],
}


def _sev_for_loss(loss: float) -> str:
    for lo, s in C.SEVERITY_BANDS:
        if loss >= lo:
            return s
    return "low"


def generate(rng: random.Random, split: str) -> dict:
    start = K.rand_date(rng, days=320)
    start -= dt.timedelta(days=start.weekday())
    end = start + dt.timedelta(days=4)
    items = []
    # Choose the RAG outcome first so green/amber/red are balanced, then build items under it.
    target = rng.choice(["green", "amber", "red"])
    max_sev = {"green": 1, "amber": 2, "red": 3}[target]
    bands = [(500, 9_999), (10_000, 99_999), (100_000, 999_999), (1_000_000, 6_000_000)]
    n_inc = rng.randint(2, 8)
    for i in range(n_inc):
        ev = rng.choice(list(SHORT_DESC))
        anchor = i == 0 and target != "green"
        b = max_sev if anchor else rng.randint(0, max_sev)
        loss = float(round(K.round_amount(rng, *bands[b])))
        if rng.random() < 0.1 and not anchor:
            loss = 0.0
        sev = _sev_for_loss(loss)
        if rng.random() < 0.15 and C.SEVERITY_ORDER.index(sev) < max_sev:  # policy floor raised it
            sev = C.SEVERITY_ORDER[C.SEVERITY_ORDER.index(sev) + 1]
        items.append({"id": f"INC-{rng.randint(1000, 9999)}", "kind": "incident", "event_type": ev,
                      "desc": rng.choice(SHORT_DESC[ev]), "severity": sev, "loss_eur": loss,
                      "status": rng.choice(["open", "open", "closed"])})
    lim_ranges = [(90, 100), (100.5, 119), (120, 150)][:max_sev]
    for i in range(rng.randint(0, 4)):
        cp = rng.choice(K.COUNTERPARTIES)
        util = round(rng.uniform(*rng.choice(lim_ranges)), 1)
        status = "hard_breach" if util >= 120 else "breach" if util > 100 else "warning"
        items.append({"id": f"LIM-{rng.randint(100, 999)}", "kind": "limit", "entity": cp[0],
                      "limit_type": rng.choice(["counterparty_credit", "settlement"]),
                      "utilisation_pct": util, "status": status})
    # unique ids
    seen = set()
    for it in items:
        while it["id"] in seen:
            it["id"] = it["id"][:4] + str(rng.randint(1000, 9999))
        seen.add(it["id"])
    rng.shuffle(items)

    style_pool = [s for s in STYLES if split == "test" or s not in HELDOUT_STYLES]
    style = rng.choice(style_pool)
    hdr = f"Risk events for the week {start.isoformat()} to {end.isoformat()}"
    lines = []
    for it in items:
        if it["kind"] == "incident":
            if style == "table":
                lines.append(f"| {it['id']} | incident | {it['event_type']} | {it['desc']} | {it['severity']} | "
                             f"{it['loss_eur']:,.0f} | {it['status']} |")
            elif style == "bullets":
                lines.append(f"- {it['id']}: {it['desc']} ({it['event_type']}), severity {it['severity']}, "
                             f"est. loss EUR {it['loss_eur']:,.0f}, {it['status']}")
            else:
                lines.append(f"{it['id']} - {it['desc']}; we rated it {it['severity']}; loss about "
                             f"EUR {it['loss_eur']:,.0f}; still {it['status']}.")
        else:
            if style == "table":
                lines.append(f"| {it['id']} | limit | {it['limit_type']} | {it['entity']} | {it['status']} | "
                             f"{it['utilisation_pct']}% | open |")
            elif style == "bullets":
                lines.append(f"- {it['id']}: {it['limit_type']} limit for {it['entity']} at "
                             f"{it['utilisation_pct']}% ({it['status']})")
            else:
                lines.append(f"{it['id']} - {it['entity']} {it['limit_type'].replace('_', ' ')} line is at "
                             f"{it['utilisation_pct']}%, which is a {it['status'].replace('_', ' ')}.")
    if style == "table":
        lines = ["| id | kind | type | detail | severity/status | loss_eur/util | status |",
                 "|---|---|---|---|---|---|---|"] + lines
    text = hdr + ":\n" + "\n".join(lines)

    inc = [i for i in items if i["kind"] == "incident"]
    lim = [i for i in items if i["kind"] == "limit"]
    by_sev = {s: sum(1 for i in inc if i["severity"] == s) for s in C.SEVERITY_ORDER}
    top = sorted(inc, key=lambda i: (-C.SEVERITY_ORDER.index(i["severity"]), -i["loss_eur"], i["id"]))[:3]
    breaches = [i for i in lim if i["status"] in ("breach", "hard_breach")]
    if by_sev["critical"] or any(i["status"] == "hard_breach" for i in lim):
        rag = "red"
    elif by_sev["high"] or breaches:
        rag = "amber"
    else:
        rag = "green"
    actions = []
    for i in sorted(inc, key=lambda i: i["id"]):
        if i["severity"] in ("high", "critical") and i["status"] == "open":
            actions.append({"item_id": i["id"], "action": "escalate_to_" + C.ESCALATION[i["severity"]]})
    for i in sorted(lim, key=lambda i: i["id"]):
        if i["status"] == "hard_breach":
            actions.append({"item_id": i["id"], "action": "escalate_to_cro"})
        elif i["status"] == "breach":
            actions.append({"item_id": i["id"], "action": "notify_head_of_treasury"})
    total = round(sum(i["loss_eur"] for i in inc), 2)
    worst = top[0] if top else None
    if rag == "green":
        headline = (f"A quiet week: {len(inc)} incidents with total estimated losses of EUR {total:,.0f} "
                    f"and no limit breaches.")
    else:
        parts = []
        if worst and worst["severity"] in ("high", "critical"):
            parts.append(f"{worst['severity']} incident {worst['id']} ({worst['desc']})")
        if breaches:
            parts.append(f"{len(breaches)} limit breach{'es' if len(breaches) > 1 else ''}")
        headline = (f"{rag.upper()}: {len(inc)} incidents totalling EUR {total:,.0f}; "
                    f"key items are {' and '.join(parts)}.")
    out = {
        "period_start": start.isoformat(), "period_end": end.isoformat(),
        "incident_count": len(inc), "total_estimated_loss_eur": total,
        "incidents_by_severity": by_sev,
        "open_incidents": sum(1 for i in inc if i["status"] == "open"),
        "top_incidents": [i["id"] for i in top],
        "limit_breaches": [i["id"] for i in sorted(breaches, key=lambda i: -i["utilisation_pct"])],
        "rag_status": rag,
        "actions": actions,
        "headline": headline,
    }
    return {"input": text, "output": out, "meta": {"style": style, "heldout_style": style in HELDOUT_STYLES}}
