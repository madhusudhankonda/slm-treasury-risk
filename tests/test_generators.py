import json
import random

import pytest
from jsonschema import Draft202012Validator

from slmgen import common as K
from slmgen import config as C
from slmgen import pii, policies, router, schemas
from slmgen.generate import TASKS


@pytest.mark.parametrize("task", list(TASKS))
@pytest.mark.parametrize("split", ["train", "test"])
def test_outputs_match_schema(task, split):
    mod, v = TASKS[task], Draft202012Validator(schemas.ALL[task])
    rng = random.Random(0)
    for _ in range(300):
        ex = mod.generate(rng, split)
        assert not list(v.iter_errors(ex["output"])), ex
        json.dumps(ex["output"])


@pytest.mark.parametrize("task", list(TASKS))
def test_heldout_styles_never_in_train(task):
    rng = random.Random(1)
    assert not any(TASKS[task].generate(rng, "train")["meta"]["heldout_style"] for _ in range(500))


def test_iban_checksums_valid():
    rng = random.Random(2)
    for _ in range(200):
        code = K.iban(rng)
        digits = "".join(str(int(ch, 36)) for ch in code[4:] + code[:4])
        assert int(digits) % 97 == 1


def test_pii_found_and_masked():
    text = "Call Anna Kowalska on +44 7700 900123 or anna.kowalska@example.com, IBAN GB29 NWBK 6016 1331 9268 19."
    ents = pii.find_pii(text)
    assert {e["type"] for e in ents} == {"PERSON", "PHONE", "EMAIL", "IBAN"}
    masked = pii.mask(text, ents)
    assert "Kowalska" not in masked and "7700" not in masked and "[IBAN_1]" in masked


def test_breach_status_matches_policy_thresholds():
    from slmgen.tasks import breach
    rng = random.Random(3)
    for _ in range(500):
        out = breach.generate(rng, "train")["output"]
        for f in out["findings"]:
            u = f["utilisation_pct"]
            assert u >= C.WARNING_PCT
            assert (f["status"] == "hard_breach") == (u >= C.HARD_BREACH_PCT)


def test_incident_severity_respects_loss_bands_and_floors():
    from slmgen.tasks import incident
    rng = random.Random(4)
    for _ in range(500):
        o = incident.generate(rng, "train")["output"]
        if o["sanctions_related"]:
            assert o["severity"] == "critical"
        if o["personal_data_involved"]:
            assert o["severity"] in ("high", "critical")
        if o["estimated_loss_eur"] and o["estimated_loss_eur"] >= 1_000_000:
            assert o["severity"] == "critical"
        assert o["escalate_to"] == C.ESCALATION[o["severity"]]


def test_router_blocks_injection_and_out_of_scope():
    rng = random.Random(5)
    for _ in range(500):
        o = router.generate(rng, "train")["output"]
        assert (o["decision"] == "block") == (o["injection_detected"] or o["route"] == "out_of_scope")


def test_policy_docs_contain_config_values():
    docs = policies.render_all()
    lim = docs["treasury_limits_policy.md"]
    for v in C.CPTY_LIMITS_BY_RATING.values():
        assert f"{v:,}" in lim
    assert all("Synthetic document" in d for d in docs.values())
