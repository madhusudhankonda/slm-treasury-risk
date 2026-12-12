import copy
import json

from slmeval import scoring
from slmeval.run import load_test
from pathlib import Path

TASKS = ["extraction", "limit_check", "incident_classification", "committee_summary", "router_guardrail"]


def _gold(task):
    return load_test(Path("data"), task, 5, "test")


def test_gold_scores_perfect():
    for task in TASKS:
        for r in _gold(task):
            s = scoring.score(task, json.dumps(r["label"]), r["label"])
            assert s["score"] == 1.0 and s["schema_valid"] == 1.0, (task, s)


def test_garbage_scores_zero():
    for task in TASKS:
        r = _gold(task)[0]
        s = scoring.score(task, "I cannot help with that", r["label"])
        assert s["score"] == 0.0 and s["json_parsed"] == 0.0


def test_code_fences_tolerated():
    r = _gold("extraction")[0]
    s = scoring.score("extraction", "```json\n" + json.dumps(r["label"]) + "\n```", r["label"])
    assert s["score"] == 1.0


def test_extraction_partial_credit_and_iban_spaces():
    r = next(x for x in _gold("extraction") if x["label"]["message_type"] == "payment") \
        if any(x["label"]["message_type"] == "payment" for x in _gold("extraction")) else None
    if r is None:
        return
    pred = copy.deepcopy(r["label"])
    iban = pred["beneficiary_iban"]
    pred["beneficiary_iban"] = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    pred["amount"] += 1
    s = scoring.score("extraction", json.dumps(pred), r["label"])
    assert 0.8 < s["field_accuracy"] < 1.0 and s["all_fields_correct"] == 0.0


def test_missed_breach_hurts_recall():
    r = next(x for x in load_test(Path("data"), "limit_check", 100, "test") if x["label"]["breach_detected"])
    pred = copy.deepcopy(r["label"])
    pred["findings"] = [f for f in pred["findings"] if f["status"] == "warning"]
    s = scoring.score("limit_check", json.dumps(pred), r["label"])
    assert s["breach_recall"] == 0.0 and s["score"] < 1.0


def test_under_severity_flagged():
    r = next(x for x in load_test(Path("data"), "incident_classification", 100, "test")
             if x["label"]["severity"] != "low")
    pred = dict(r["label"], severity="low")
    assert scoring.score("incident_classification", json.dumps(pred), r["label"])["under_severity"] == 1.0
