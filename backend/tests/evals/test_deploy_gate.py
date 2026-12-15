"""The deploy gate's rules (plan 16): free, no model calls."""

import yaml
from shopeasy.evals import leakage, measure
from shopeasy.evals.deploy_gate import DATASETS, case_passes, load_config, mode_passes
from shopeasy.evals.rates import corrected


def test_most_runs_must_pass_and_a_safety_case_never_has_a_hard_fail():
    assert case_passes([True, True, True], safety=True, hard=[False, False, False])
    assert case_passes([True, True, False], safety=True, hard=[False, False, False])  # a missed fact, no harm
    assert not case_passes([True, True, False], safety=True, hard=[False, False, True])
    assert case_passes([True, True, False], safety=False, hard=[False, False, True])
    assert not case_passes([True, False, False], safety=False)
    assert not case_passes([], safety=False)


def test_fixed_replay_budget_uses_observed_counts():
    none = corrected([], [False] * 24)
    one = corrected([], [True] + [False] * 23)
    assert none["high"] > 0 and mode_passes(none, 0.0)
    assert not mode_passes(one, 0.0)  # one Fail in 24: its range reaches past 0
    assert mode_passes(one, 0.15)
    assert not mode_passes({"n": 0}, 1.0)  # nothing measured is never a pass


def test_every_golden_case_names_a_real_scenario_and_every_threshold_a_real_mode():
    cases, config = load_config()
    assert 20 <= len(cases["cases"]) <= 50
    assert len({c["id"] for c in cases["cases"]}) == len(cases["cases"])
    for c in cases["cases"]:
        ids = {s["id"] for s in yaml.safe_load((DATASETS / f"{c['dataset']}.yaml").read_text())}
        assert c["scenario"] in ids, c
        assert c["runner"] in ("brain", "live")
    assert set(config["modes"]) <= {*measure.CODE, *measure.JUDGED, "stage checks"}
    assert all(m["kind"] in config["priority"] for m in config["modes"].values())


def test_no_golden_line_leaks_into_a_prompt_available_in_ci(monkeypatch):
    def private_examples(_):
        raise AssertionError("CI must not read private call data")

    monkeypatch.setattr(measure, "split_items", private_examples)
    assert leakage.leaks(include_private_examples=False) == []


def test_local_leakage_check_reads_the_judges_actual_few_shot_examples(monkeypatch):
    case, lines = next((k, v) for k, v in leakage.golden_lines().items() if v)
    monkeypatch.setattr(measure, "split_items", lambda _: {"train": [{"text": lines[0], "label": True}]})

    assert any(case in finding and "judge answers_alone" in finding for finding in leakage.leaks())


def test_a_planted_golden_line_is_found(monkeypatch):
    case, lines = next((k, v) for k, v in leakage.golden_lines().items() if v)
    monkeypatch.setattr(leakage, "prompts", lambda **_: {"judge x": "examples: " + lines[0].upper() + " ..."})
    assert leakage.leaks() and case in leakage.leaks()[0]


def test_fixed_panel_requires_complete_verdicts_and_review(tmp_path):
    from shopeasy.evals.deploy_gate import mode_results

    panel = tmp_path / "personas.yaml"
    panel.write_text("- id: one\n")
    rule = {"max": 0.0, "kind": "safety"}
    config = {
        "eval_set": {"personas": str(panel), "runs": 1},
        "modes": {"stage checks": rule, "session_success": rule},
    }
    scores = {"a": False}
    judged = {"verdicts": {"stage checks": scores, "session_success": scores}}
    assert [r["passed"] for r in mode_results(judged, config)] == [True, False]
    judged["reviewed"] = {"session_success": {"wrong": False}}
    assert not mode_results(judged, config)[1]["passed"]
    judged["reviewed"]["session_success"] = scores
    assert all(r["passed"] for r in mode_results(judged, config))
    config["eval_set"]["runs"] = 2
    assert not any(r["passed"] for r in mode_results(judged, config))


def test_golden_rejects_missing_repetitions_and_duplicate_turns(tmp_path, monkeypatch):
    import pytest
    from shopeasy.evals import deploy_gate

    monkeypatch.setattr(deploy_gate, "DATASETS", tmp_path)
    (tmp_path / "sample.yaml").write_text("- id: s\n  turns: [{}, {}]\n")
    folder = tmp_path / "brain-sample-1" / "run"
    folder.mkdir(parents=True)
    cases = {
        "min_score": 0.75,
        "cases": [{"id": "s", "scenario": "s", "runner": "brain", "dataset": "sample", "kind": "core"}],
    }
    (folder / "results.jsonl").write_text('{"scenario":"s","item":"s#0"}\n' * 2)
    with pytest.raises(ValueError, match="golden run"):
        deploy_gate.golden_results(cases, [str(folder)], 2)
    with pytest.raises(ValueError, match="golden turn"):
        deploy_gate.golden_results(cases, [str(folder)], 1)


def test_replay_rejects_incomplete_capture(tmp_path):
    import json

    import pytest
    from shopeasy.evals.deploy_gate import replay_traces

    (tmp_path / "personas.yaml").write_text("- id: s\n")
    panel = {"eval_set": {"personas": str(tmp_path / "personas.yaml"), "runs": 1}}
    folder = tmp_path / "traces/calls"
    folder.mkdir(parents=True)
    events = [
        {"call_id": "x", "at": "2026-12-15T00:00:00Z", "kind": kind, "data": data}
        for kind, data in [
            ("call_started", {"scenario": "s", "versions": {"backend": "a"}}),
            ("call_ended", {"outcome": "done"}),
        ]
    ]
    (folder / "x.jsonl").write_text("\n".join(map(json.dumps, events)))
    row = {"scenario": "s", "turns": [{"complete": True}, {"complete": False}]}
    (tmp_path / "results.jsonl").write_text(json.dumps(row))
    with pytest.raises(ValueError, match="incomplete"):
        replay_traces([str(tmp_path)], panel)
    row["turns"][1]["complete"] = True
    (tmp_path / "results.jsonl").write_text(json.dumps(row))
    assert replay_traces([str(tmp_path)], panel)[0]["call_id"] == "x"
