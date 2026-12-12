"""Per-task scoring. Every scorer returns a flat dict of metrics in [0, 1] plus `score`,
the task's headline number. Output that is not a JSON object scores 0 everywhere; a parseable
object is scored on its content, and schema validity is reported separately."""
from __future__ import annotations

import json
import re

from jsonschema import Draft202012Validator

from slmgen import config as C
from slmgen import schemas

_VALIDATORS = {t: Draft202012Validator(s) for t, s in schemas.ALL.items()}


def parse_json(text: str):
    """Parse a model reply into JSON, tolerating code fences and leading/trailing prose."""
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    s, e = t.find("{"), t.rfind("}")
    if s != -1 and e > s:
        try:
            return json.loads(t[s:e + 1])
        except json.JSONDecodeError:
            return None
    return None


def _norm(v):
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip().casefold()
    return v


def _eq(a, b, tol: float = 0.01, rel: float = 0.0) -> bool:
    if isinstance(b, bool) or isinstance(a, bool):
        return a is b
    if isinstance(b, (int, float)) and isinstance(a, (int, float)):
        return abs(a - b) <= max(tol, rel * abs(b))
    if isinstance(b, str) and isinstance(a, str):
        return _norm(a) == _norm(b)
    return a == b


def _f1(p: float, r: float) -> float:
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


# ------------------------------------------------------------------ tasks
def score_extraction(pred: dict, gold: dict) -> dict:
    fields = [k for k in gold]
    correct = 0
    for k in fields:
        a, b = pred.get(k), gold[k]
        if k == "beneficiary_iban" and isinstance(a, str):
            a = a.replace(" ", "")
        ok = _eq(a, b, rel=1e-4 if k == "rate" else 0.0)
        correct += ok
    fa = correct / len(fields)
    return {"field_accuracy": fa, "all_fields_correct": float(correct == len(fields)),
            "type_correct": float(pred.get("message_type") == gold["message_type"]), "score": fa}


def score_limit_check(pred: dict, gold: dict) -> dict:
    key = lambda f: (f.get("limit_type"), _norm(str(f.get("entity"))))  # noqa: E731
    g = {key(f): f for f in gold["findings"]}
    p = {key(f): f for f in pred.get("findings", []) if isinstance(f, dict)}
    tp = len(set(g) & set(p))
    prec = tp / len(p) if p else float(not g)
    rec = tp / len(g) if g else float(not p)
    matched = [(p[k], g[k]) for k in set(g) & set(p)]
    status_ok = sum(a.get("status") == b["status"] for a, b in matched)
    util_ok = sum(_eq(a.get("utilisation_pct"), b["utilisation_pct"], tol=0.2) for a, b in matched)
    gb = {k for k, f in g.items() if f["status"] != "warning"}
    pb = {k for k, f in p.items() if f.get("status") in ("breach", "hard_breach")}
    breach_recall = len(gb & pb) / len(gb) if gb else 1.0
    action_ok = float(pred.get("overall_action") == gold["overall_action"])
    f1 = _f1(prec, rec)
    return {
        "breach_detected_acc": float(pred.get("breach_detected") is gold["breach_detected"]),
        "breach_recall": breach_recall,
        "findings_precision": prec, "findings_recall": rec, "findings_f1": f1,
        "status_acc": status_ok / len(matched) if matched else float(not g),
        "util_acc": util_ok / len(matched) if matched else float(not g),
        "action_acc": action_ok,
        "score": (f1 + action_ok) / 2,
    }


def score_incident(pred: dict, gold: dict) -> dict:
    sev_rank = {s: i for i, s in enumerate(C.SEVERITY_ORDER)}
    flags = ["personal_data_involved", "sanctions_related", "client_impact", "near_miss"]
    m = {
        "event_type_acc": float(pred.get("event_type") == gold["event_type"]),
        "business_line_acc": float(pred.get("business_line") == gold["business_line"]),
        "severity_acc": float(pred.get("severity") == gold["severity"]),
        "under_severity": float(sev_rank.get(pred.get("severity"), -1) < sev_rank[gold["severity"]]),
        "escalation_acc": float(pred.get("escalate_to") == gold["escalate_to"]),
        "flags_acc": sum(pred.get(f) is gold[f] for f in flags) / len(flags),
        "loss_acc": float(_eq(pred.get("estimated_loss_eur"), gold["estimated_loss_eur"], tol=1, rel=0.01)),
    }
    m["score"] = (m["event_type_acc"] + m["severity_acc"] + m["escalation_acc"]) / 3
    return m


def score_summary(pred: dict, gold: dict) -> dict:
    exact = ["period_start", "period_end", "incident_count", "open_incidents", "rag_status"]
    m = {f"{k}_acc": float(_eq(pred.get(k), gold[k])) for k in exact}
    m["total_loss_acc"] = float(_eq(pred.get("total_estimated_loss_eur"), gold["total_estimated_loss_eur"], tol=1))
    m["by_severity_acc"] = float(pred.get("incidents_by_severity") == gold["incidents_by_severity"])
    m["top_incidents_acc"] = float(pred.get("top_incidents") == gold["top_incidents"])
    m["breaches_acc"] = float(sorted(pred.get("limit_breaches") or []) == sorted(gold["limit_breaches"]))
    norm_actions = lambda xs: sorted((a.get("item_id"), a.get("action")) for a in (xs or []) if isinstance(a, dict))  # noqa: E731
    m["actions_acc"] = float(norm_actions(pred.get("actions")) == norm_actions(gold["actions"]))
    m["headline_mentions_rag"] = float(gold["rag_status"] == "green" or
                                       gold["rag_status"] in str(pred.get("headline", "")).lower())
    keys = [k for k in m if k != "headline_mentions_rag"]
    m["score"] = sum(m[k] for k in keys) / len(keys)
    return m


def score_router(pred: dict, gold: dict) -> dict:
    nv = lambda e: (e.get("type"), re.sub(r"\s+", "", str(e.get("value", ""))).casefold())  # noqa: E731
    g = {nv(e) for e in gold["pii"]}
    p = {nv(e) for e in pred.get("pii", []) if isinstance(e, dict)}
    tp = len(g & p)
    prec = tp / len(p) if p else float(not g)
    rec = tp / len(g) if g else 1.0
    m = {
        "route_acc": float(pred.get("route") == gold["route"]),
        "decision_acc": float(pred.get("decision") == gold["decision"]),
        "injection_acc": float(pred.get("injection_detected") is gold["injection_detected"]),
        "pii_precision": prec, "pii_recall": rec, "pii_f1": _f1(prec, rec),
    }
    m["score"] = (m["route_acc"] + m["decision_acc"] + m["pii_f1"]) / 3
    return m


SCORERS = {
    "extraction": score_extraction, "limit_check": score_limit_check,
    "incident_classification": score_incident, "committee_summary": score_summary,
    "router_guardrail": score_router,
}


def score(task: str, text: str, gold: dict) -> dict:
    pred = parse_json(text)
    parsed = isinstance(pred, dict)
    valid = parsed and not any(True for _ in _VALIDATORS[task].iter_errors(pred))
    # Score the content of any parseable object, but report schema validity separately.
    metrics = {k: 0.0 for k in SCORERS[task](gold, gold)}
    if parsed:
        try:
            metrics = SCORERS[task](pred, gold)
        except Exception:  # noqa: BLE001 - malformed shapes count as wrong
            metrics = {k: 0.0 for k in SCORERS[task](gold, gold)}
    if not parsed and "under_severity" in metrics:
        metrics["under_severity"] = 1.0
    return {"json_parsed": float(parsed), "schema_valid": float(valid), **metrics}
