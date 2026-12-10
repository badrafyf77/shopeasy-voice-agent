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


def test_the_high_end_of_the_range_decides():
    none = corrected([], [False] * 24)
    one = corrected([], [True] + [False] * 23)
    assert mode_passes(none, 0.0)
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
