"""The release gate's verdict on finished runs (free): hard fails, errors, language drops, regression list."""

import json

from shopeasy.evals.gate import judge, latest_passed, report


def run(tmp, name, items, languages, hard_fails=0, errors=()):
    d = tmp / name
    d.mkdir()
    summary = {"all": {"hard_fails": hard_fails}, "language": {k: {"score": v} for k, v in languages.items()},
               "errors": list(errors)}  # fmt: skip
    (d / "summary.json").write_text(json.dumps({"cost": 0.01, "summary": summary}))
    (d / "results.jsonl").write_text(
        "".join(json.dumps({"item": k, "score": {"overall": v}}) + "\n" for k, v in items.items())
    )
    return d


def test_first_gate_passes_on_clean_runs_and_becomes_the_previous_version(tmp_path):
    runs = {"L1": [run(tmp_path, "a", {"x#0": 1.0, "y#0": 0.5}, {"darija": 0.9, "fr": 1.0})]}
    gate = judge(runs, tests_ok=True, previous=None) | {"id": "gate-1", "git": "abc"}
    assert gate["passed"] and gate["regressions"] == []
    assert "PASSED" in report(gate, None) and "first gate" in report(gate, None)
    (tmp_path / "gate-1").mkdir()
    (tmp_path / "gate-1" / "gate.json").write_text(json.dumps(gate))
    assert latest_passed(tmp_path)["id"] == "gate-1"


def test_hard_fails_errors_failed_tests_and_language_drops_fail_the_gate_and_drops_are_listed(tmp_path):
    before = judge(
        {"L1": [run(tmp_path, "a", {"x#0": 1.0, "y#0": 0.5}, {"darija": 0.9, "fr": 1.0})]}, True, None
    )
    before["id"] = "gate-1"
    small_drop = judge(
        {"L1": [run(tmp_path, "b", {"x#0": 0.9, "y#0": 0.6}, {"darija": 0.88, "fr": 1.0})]}, True, before
    )
    assert small_drop["passed"] and small_drop["regressions"] == ["L1 x#0: 1.00 → 0.90"]  # within tolerance
    bad = judge({"L1": [run(tmp_path, "c", {"x#0": 1.0}, {"darija": 0.8, "fr": 1.0}, hard_fails=1, errors=["s"])]},
                False, before)  # fmt: skip
    assert not bad["passed"] and len(bad["failures"]) == 4
    assert "L1 darija: 0.80 < previous 0.90" in bad["failures"]


def test_live_runs_are_compared_turn_by_turn(tmp_path):
    d = tmp_path / "live"
    d.mkdir()
    (d / "summary.json").write_text(json.dumps({"summary": {"all": {"hard_fails": 0}, "language": {}}}))
    record = {"scenario": "talk-darija-02", "tickets": [], "turns": [{"customer": None, "t0": 0, "messages": []},
              {"customer": "Wach nti robot?", "t0": 0, "messages": []}]}  # fmt: skip
    (d / "results.jsonl").write_text(json.dumps(record) + "\n")
    assert set(judge({"L2": [d]}, True, None)["levels"]["L2"]["items"]) == {
        "talk-darija-02#0",
        "talk-darija-02#1",
    }


def test_repeated_runs_are_averaged_and_a_failing_first_gate_is_still_the_baseline(tmp_path):
    runs = [
        run(tmp_path, "a", {"x#0": 1.0}, {"darija": 0.8}),
        run(tmp_path, "b", {"x#0": 0.5}, {"darija": 1.0}),
    ]
    gate = judge({"L2": runs}, True, None)
    assert gate["levels"]["L2"]["languages"] == {"darija": 0.9} and gate["levels"]["L2"]["items"] == {
        "x#0": 0.75
    }
    failed = judge({"L2": [run(tmp_path, "c", {}, {"darija": 1.0}, hard_fails=1)]}, True, None) | {
        "id": "gate-1"
    }
    (tmp_path / "gate-1").mkdir()
    (tmp_path / "gate-1" / "gate.json").write_text(json.dumps(failed))
    assert not failed["passed"] and latest_passed(tmp_path)["id"] == "gate-1"
    (tmp_path / "gate-2").mkdir()  # a second failed attempt does not replace the baseline
    (tmp_path / "gate-2" / "gate.json").write_text(json.dumps(failed | {"id": "gate-2"}))
    assert latest_passed(tmp_path)["id"] == "gate-1"
    (tmp_path / "gate-3").mkdir()  # a passed gate does
    (tmp_path / "gate-3" / "gate.json").write_text(json.dumps(failed | {"id": "gate-3", "passed": True}))
    assert latest_passed(tmp_path)["id"] == "gate-3"
