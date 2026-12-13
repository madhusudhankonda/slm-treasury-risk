import json

from demo import engine
from slmeval import backends


def test_field_diff_marks_matches_and_misses():
    gold = {"a": 1.0, "b": "EUR", "c": [1, 2]}
    rows = {r["field"]: r["match"] for r in engine.field_diff({"a": 1, "b": "eur", "c": [2], "x": 0}, gold)}
    assert rows == {"a": "✅", "b": "✅", "c": "❌", "x": "➕ extra"}


def test_run_scores_against_gold(monkeypatch):
    rec = engine.examples("extraction")[0]

    class Fake:
        def complete(self, system, user, schema=None):
            assert user == engine.example_input(rec)
            return backends.Completion(json.dumps(rec["label"]), 0.5, 100, 20)

    monkeypatch.setattr(engine.ModelSpec, "make", lambda self: Fake())
    res = engine.run("extraction", engine.example_input(rec), engine.ModelSpec("ollama", "fake"), rec["label"])
    assert res.scores["score"] == 1.0 and res.schema_errors == [] and res.cost_usd is None


def test_runs_reads_results(tmp_path):
    from slmeval import run
    run.main(["--backend", "gold", "--n", "3", "--out", str(tmp_path), "--name", "demo"])
    (r,) = engine.runs(tmp_path)
    assert r["name"] == "demo" and r["tasks"]["extraction"]["score"] == 1.0
    assert len(engine.run_rows("demo", "limit_check", tmp_path)) == 3
