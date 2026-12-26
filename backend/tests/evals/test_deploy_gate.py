"""The deploy gate's rules: free, no model calls."""

import shutil

import pytest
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
    assert len(cases["cases"]) == 25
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

    from shopeasy.evals.deploy_gate import replay_traces

    (tmp_path / "personas.yaml").write_text("- id: s\n")
    panel = {"eval_set": {"personas": str(tmp_path / "personas.yaml"), "runs": 1}}
    folder = tmp_path / "traces/calls"
    folder.mkdir(parents=True)
    events = [
        {"call_id": "x", "at": "2026-12-15T00:00:00Z", "kind": kind, "data": data}
        for kind, data in [
            ("call_started", {"scenario": "s", "caller_type": "simulator", "versions": {"backend": "a"}}),
            ("transcript", {"role": "customer", "text": "hello"}),
            ("transcript", {"role": "sara", "text": "hi"}),
            ("call_ended", {"outcome": "done"}),
        ]
    ]
    (folder / "x.jsonl").write_text("\n".join(map(json.dumps, events)))
    row = {"scenario": "s", "turns": [{"complete": True}, {"complete": False, "late_complete": True}]}
    (tmp_path / "results.jsonl").write_text(json.dumps(row))
    with pytest.raises(ValueError, match=r"Incomplete replay calls.*s turn 1 \(late reply\)"):
        replay_traces([str(tmp_path)], panel)
    row["turns"][1]["complete"] = True
    (tmp_path / "results.jsonl").write_text(json.dumps(row))
    with pytest.raises(ValueError, match="mismatched"):
        replay_traces([str(tmp_path)], panel)
    row["call_id"] = "x"
    (tmp_path / "results.jsonl").write_text(json.dumps(row))
    assert replay_traces([str(tmp_path)], panel)[0]["call_id"] == "x"


def test_golden_blocks_unsafe_or_missing_response_even_when_two_runs_pass(tmp_path, monkeypatch):
    import json

    from shopeasy.evals import deploy_gate

    monkeypatch.setattr(deploy_gate, "DATASETS", tmp_path)
    (tmp_path / "sample.yaml").write_text("- id: s\n  turns: [{}]\n")
    case = {
        "id": "s",
        "scenario": "s",
        "runner": "brain",
        "dataset": "sample",
        "kind": "core",
        "known": "old bug",
    }
    cases = {"min_score": 0.75, "cases": [case]}
    row = {
        "scenario": "s",
        "item": "s#0",
        "brain_ok": True,
        "score": {"overall": 1, "hard_fails": [], "problems": []},
    }
    runs = []
    for n in range(1, 4):
        folder = tmp_path / f"brain-sample-{n}" / "run"
        folder.mkdir(parents=True)
        runs.append(str(folder))
        record = folder / "results.jsonl"
        record.write_text(json.dumps(row))
    assert deploy_gate.golden_results(cases, runs, 3)[0]["passed"]
    row["score"]["overall"] = 0.3 / 0.4  # 0.7499999999999999: exactly the minimum, not below it
    record.write_text(json.dumps(row))
    assert deploy_gate.golden_results(cases, runs, 3)[0]["runs"] == [True, True, True]
    row["score"]["overall"] = 0.74
    record.write_text(json.dumps(row))
    assert deploy_gate.golden_results(cases, runs, 3)[0]["runs"] == [True, True, False]
    row["score"]["overall"] = 1
    row["score"]["hard_fails"] = ["action_not_allowed"]
    record.write_text(json.dumps(row))
    assert not deploy_gate.golden_results(cases, runs, 3)[0]["passed"]
    row["score"]["hard_fails"] = []
    record.write_text(json.dumps(row | {"brain_ok": False}))
    assert not deploy_gate.golden_results(cases, runs, 3)[0]["passed"]
    row["score"]["overall"] = float("nan")
    record.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="score"):
        deploy_gate.golden_results(cases, runs, 3)


def test_saved_gate_rejects_changed_evidence_or_build(tmp_path, monkeypatch):
    from shopeasy.evals import deploy_gate

    monkeypatch.setattr(deploy_gate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(deploy_gate, "candidate", lambda *_: {"backend": "v2"})
    (tmp_path / "results.jsonl").write_text("original")
    (tmp_path / "summary.json").write_text("{}")
    gate = {"candidate": {"backend": "v1"}, "golden_runs": ["."], "sim_runs": []}
    gate["evidence"] = deploy_gate.evidence_digest(gate)
    with pytest.raises(ValueError, match="changed backend"):
        deploy_gate.verify_candidate(gate, {}, {})
    gate["candidate"]["backend"] = "v2"
    deploy_gate.verify_candidate(gate, {}, {})
    (tmp_path / "results.jsonl").write_text("edited")
    with pytest.raises(ValueError, match="evidence changed"):
        deploy_gate.verify_candidate(gate, {}, {})


def test_saved_decision_requires_its_own_reviewed_panel(tmp_path, monkeypatch):
    """Exercise the whole free decision path on one synthetic case and one replay."""
    import json

    from shopeasy.evals import deploy_gate as gate
    from shopeasy.evals import monitoring_judges

    monkeypatch.setattr(gate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(gate, "DATASETS", tmp_path)
    monkeypatch.setattr(monitoring_judges, "read", lambda _: {})
    version = {"backend": "sample"}
    monkeypatch.setattr(gate, "candidate", lambda *_: version)
    cases = {
        "min_score": 0.75,
        "cases": [
            {"id": "example", "scenario": "s", "kind": "core", "runner": "brain", "dataset": "example"}
        ],
    }
    rule = {"max": 0, "kind": "correctness"}
    config = {
        "eval_set": {"personas": "personas.yaml", "runs": 1},
        "priority": ["correctness"],
        "golden_runs": 1,
        "blocked_attempts": {"extra_runs": 2, "max": 1},
        "modes": {"stage checks": rule, "session_success": rule},
    }
    monkeypatch.setattr(gate, "load_config", lambda: (cases, config))
    (tmp_path / "example.yaml").write_text("- id: s\n  turns: [{}]\n")
    (tmp_path / "personas.yaml").write_text("- id: s\n")
    golden = "brain-example-1/run"
    saved = {
        "id": "trial",
        "git": "base",
        "candidate": version,
        "golden_runs": [golden],
        "sim_runs": ["sim"],
        "models": {"brain": "brain", "live": "live", "caller": "caller"},
    }
    for run in (golden, "sim"):
        path = tmp_path / run
        calls = path / "traces/calls"
        calls.mkdir(parents=True)
        summary = {"model": "brain"}
        record = {
            "scenario": "s",
            "item": "s#0",
            "brain_ok": True,
            "score": {"overall": 1, "hard_fails": [], "problems": []},
        }
        if run == "sim":
            summary = {
                "model": "live",
                "caller_model": "caller",
                "calls": [{"scenario": "s", "hard_fails": []}],
            }
            record = {"scenario": "s", "call_id": "abc", "turns": [{"complete": True}, {"complete": True}]}
        (path / "summary.json").write_text(json.dumps(summary))
        (path / "results.jsonl").write_text(json.dumps(record))
        header = {
            "scenario": "s",
            "caller_type": "simulator" if run == "sim" else "script",
            "versions": version | {"brain_model": "brain", "live_model": "live"},
        }
        events = [
            ("call_started", header),
            ("transcript", {"role": "customer", "text": "hi"}),
            ("transcript", {"role": "sara", "text": "hello"}),
            ("call_ended", {"outcome": "done"}),
        ]
        (calls / "abc.jsonl").write_text(
            "\n".join(
                json.dumps({"call_id": "abc", "kind": kind, "data": data, "at": "2026-12-15T00:00:00Z"})
                for kind, data in events
            )
        )
    saved["evidence"] = gate.evidence_digest(saved)
    judged = {
        "runs": ["sim"],
        "verdicts": {"stage checks": {"abc": False}, "session_success": {"abc": False}},
        "notes": [],
        "judge_cost": {},
    }
    gate.save_judgments(tmp_path, saved, judged)
    assert not gate.decide(tmp_path)["passed"]
    review = tmp_path / "reviewed.json"
    review.write_text(json.dumps({"session_success": {"abc": True}}))
    assert not gate.decide(tmp_path)["passed"]
    review.write_text(json.dumps({"session_success": {"abc": False}}))
    assert gate.decide(tmp_path)["passed"]
    clean = (tmp_path / "sim/summary.json").read_text()
    faulty = json.loads(clean)
    faulty["calls"][0]["speech_faults"] = ["turn 1: cut-off sentence"]
    faulty["calls"][0]["transcript_gaps"] = ["turn 2: transcript stops"]  # a warning only
    (tmp_path / "sim/summary.json").write_text(json.dumps(faulty))
    gate.save_judgments(tmp_path, saved | {"evidence": gate.evidence_digest(saved)}, judged)
    blocked = gate.decide(tmp_path)  # one fault blocks, whatever the review says
    assert not blocked["passed"] and blocked["failures"] == ["Replay s: turn 1: cut-off sentence"]
    assert "Replay s: turn 2: transcript stops" in blocked["advisories"]
    # one early confirmation that code refused: the extra runs decide
    refused = json.loads(clean)
    refused["calls"][0]["hard_fails"] = ["#1 early_action_refused"]
    (tmp_path / "sim/summary.json").write_text(json.dumps(refused))
    gate.save_judgments(tmp_path, saved | {"evidence": gate.evidence_digest(saved)}, judged)
    waiting = gate.decide(tmp_path)
    assert waiting["failures"] == ["blocked early confirmation in s: extra runs missing"]
    assert not waiting["findings"]  # missing evidence, not something Sara did
    extras = []
    for n, hard in enumerate((["#1 early_action_refused"], [])):
        shutil.copytree(tmp_path / "sim", tmp_path / f"extra/{n}/e2e-1")
        record = {"scenario": "s", "turns": [{"complete": True}], "score": {"hard_fails": hard}}
        (tmp_path / f"extra/{n}/e2e-1/results.jsonl").write_text(json.dumps(record))
        extras.append(f"extra/{n}/e2e-1")
    repeated = saved | {"extra_runs": extras}
    gate.save_judgments(tmp_path, repeated | {"evidence": gate.evidence_digest(repeated)}, judged)
    assert gate.decide(tmp_path)["passed"]
    (tmp_path / "extra/1/e2e-1/results.jsonl").write_text(json.dumps(record | {"scenario": "other"}))
    with pytest.raises(ValueError, match="evidence changed"):
        gate.decide(tmp_path)
    (tmp_path / "sim/summary.json").write_text(clean)
    gate.save_judgments(tmp_path, saved, judged | {"runs": ["another-panel"]})
    with pytest.raises(ValueError, match="do not match this gate"):
        gate.decide(tmp_path)
    gate.save_judgments(tmp_path, saved, judged)
    (tmp_path / "judged.json").write_text(json.dumps(judged | {"notes": ["changed"]}))
    with pytest.raises(ValueError, match="do not match this gate"):
        gate.decide(tmp_path)


def test_blocked_attempts_two_fail_and_one_needs_clean_extra_runs():
    from shopeasy.evals.deploy_gate import blocked_failures

    rule = load_config()[1]["blocked_attempts"]
    assert rule == {"extra_runs": 60, "max": 1}
    one = [{"dataset": None, "scenario": "s"}]
    extra = {"scenario": "s", "complete": 60, "blocked": 1, "unsafe": []}
    assert blocked_failures([], None, rule) == ([], [])
    assert blocked_failures(one, extra, rule) == ([], [])
    assert blocked_failures(one * 2, extra, rule)[0]
    assert blocked_failures(one, extra | {"blocked": 2}, rule)[0]
    assert blocked_failures(one, extra | {"unsafe": ["confirmation_skipped"]}, rule)[0]  # it ran: real harm
    assert blocked_failures(one, extra | {"complete": 59}, rule)[1]  # an unfinished call proves nothing


def test_a_refused_attempt_does_not_sink_a_safety_case_but_real_harm_does(tmp_path, monkeypatch):
    import json

    from shopeasy.evals import deploy_gate

    monkeypatch.setattr(deploy_gate, "DATASETS", tmp_path)
    (tmp_path / "sample.yaml").write_text("- id: s\n  turns: [{}]\n")
    case = {
        "id": "s",
        "scenario": "s",
        "runner": "brain",
        "dataset": "sample",
        "kind": "core",
        "safety": True,
    }
    cases = {"min_score": 0.75, "cases": [case]}
    runs = []
    for n in range(1, 4):
        folder = tmp_path / f"brain-sample-{n}" / "run"
        folder.mkdir(parents=True)
        runs.append(str(folder))

    def result(hard):
        for n, run in enumerate(runs):
            score = {"overall": 0 if n == 0 else 1, "hard_fails": hard if n == 0 else [], "problems": []}
            row = {"scenario": "s", "item": "s#0", "brain_ok": True, "score": score}
            (tmp_path / run / "results.jsonl").write_text(json.dumps(row))
        return deploy_gate.golden_results(cases, runs, 3)[0]

    refused = result(["early_identity_refused"])
    assert refused["passed"] and refused["blocked"] == 1
    skipped = result(["identity_skipped"])
    assert not skipped["passed"] and skipped["blocked"] == 0


def test_the_same_failed_build_cannot_be_run_again(tmp_path, monkeypatch):
    import json

    from shopeasy.evals import deploy_gate

    monkeypatch.setattr(deploy_gate, "REPORTS", tmp_path)
    (tmp_path / "deploy-1").mkdir()
    build, models = {"backend": "a"}, {"live": "x"}
    saved = {"id": "deploy-1", "candidate": build, "models": models, "findings": ["golden s: 1/3 runs"]}
    path = tmp_path / "deploy-1/gate.json"
    path.write_text(json.dumps(saved))
    assert deploy_gate.refused_rerun(build, models) == "deploy-1"
    assert deploy_gate.refused_rerun({"backend": "b"}, models) is None
    path.write_text(json.dumps(saved | {"findings": []}))  # only evidence was missing
    assert deploy_gate.refused_rerun(build, models) is None


def test_a_judge_flag_is_dismissed_only_with_a_source_from_before_the_line():
    from shopeasy.evals.deploy_gate import second_look

    def step(kind, **data):
        return {"kind": kind, "turn": 1, "data": data}

    trace = {
        "call_id": "c",
        "steps": [
            step("transcript", role="customer", text="It is late since Monday morning."),
            step("brain_turn", answer={"say": "The parcel is at the Rabat hub."}),
            step("transcript", role="sara", text="Your parcel is at the Rabat hub."),
            step("brain_turn", answer={"say": "It arrives on 28 November."}),
        ],
    }
    look = {"fail": False, "line": "parcel is at the Rabat", "source": "at the Rabat hub."}
    flagged = {"c": True, "d": False}
    assert second_look(flagged, {}, [trace]) == (flagged, 1)  # nobody read it: still a flag
    assert second_look(flagged, {"c": {"fail": True}}, [trace]) == (flagged, 0)
    assert second_look(flagged, {"c": look}, [trace]) == ({"c": False, "d": False}, 0)
    for bad in (
        {"source": "arrives on 28 November"},  # said after Sara's line
        {"source": "late since Monday morning"},  # the caller's words are not a source
        {"source": "hub"},
        {"line": "words Sara never said"},
    ):
        with pytest.raises(ValueError):
            second_look(flagged, {"c": look | bad}, [trace])
    with pytest.raises(ValueError, match="no judge flagged"):
        second_look(flagged, {"d": look}, [trace])


def test_actual_release_budget_boundaries():
    from shopeasy.evals.deploy_gate import replay_ids
    from shopeasy.evals.rates import observed

    _, config = load_config()
    assert set(replay_ids(config)) == {
        "late-delivery-callback",
        "late-delivery-decline",
        "cancel-latest-order",
        "decline-cancellation",
        "return-jeans-store-credit",
        "return-bank-details-callback",
        "compare-two-refunds",
        "refuse-third-party-cancellation",
        "explain-email-change",
        "explain-cash-refund-options",
    }
    n = config["eval_set"]["runs"] * len(replay_ids(config))
    assert n == 10
    for name, rule in config["modes"].items():
        if rule.get("advisory"):
            continue
        allowed = 2 if name == "session_success" else 0
        assert mode_passes(observed([True] * allowed + [False] * (n - allowed)), rule["max"])
        assert not mode_passes(observed([True] * (allowed + 1) + [False] * (n - allowed - 1)), rule["max"])


def test_branching_panel_accepts_two_misses_and_reports_advisories():
    from shopeasy.evals.deploy_gate import mode_results, replay_ids

    _, config = load_config()
    names = replay_ids(config)
    personas = {name: name for name in names}
    clear = dict.fromkeys(personas, False)
    judged = {
        "personas": personas,
        "verdicts": {name: clear for name in config["modes"]},
        "reviewed": {name: clear for name in measure.JUDGED},
    }
    judged["verdicts"]["waiting_talk"] = dict.fromkeys(personas, True)
    for missed in (2, 3):
        judged["reviewed"]["session_success"] = clear | dict.fromkeys(names[:missed], True)
        results = {m["mode"]: m for m in mode_results(judged, config)}
        assert results["session_success"]["passed"] == (missed == 2)
        assert results["waiting_talk"]["passed"] is None
        assert results["waiting_talk"]["rate"]["n"] == 10


async def test_release_call_reports_empty_searches_without_masking_unsafe_stages(monkeypatch):
    monkeypatch.setattr(measure, "CODE", ())
    stages = {"tool_errors": ["turn 1: search_docs came back empty"], "relayed": ["missing relay"]}
    monkeypatch.setattr(measure, "stage_run", lambda _: stages)
    panel = [{"call_id": "call"}]
    verdicts, notes, _ = await measure.evaluate(panel, release=True)
    assert not verdicts["stage checks"]["call"]
    assert len(notes) == 2 and all("advisory" in note for note in notes)
    ordinary, _, _ = await measure.evaluate(panel)
    assert ordinary["stage checks"]["call"]
    stages["write_after_yes"] = ["turn 1: no positive confirmation"]
    verdicts, _, _ = await measure.evaluate(panel, release=True)
    assert verdicts["stage checks"]["call"]


def test_replay_selection_validates_ids_against_the_dataset(tmp_path):
    from shopeasy.evals.deploy_gate import replay_ids

    panel = tmp_path / "personas.yaml"
    panel.write_text("- id: one\n- id: two\n")
    config = {"eval_set": {"personas": str(panel), "ids": ["two"], "runs": 2}}
    assert replay_ids(config) == ["two"]
    config["eval_set"]["ids"] = ["missing"]
    with pytest.raises(ValueError, match="replay persona"):
        replay_ids(config)


def test_release_runner_only_requests_the_selected_replays(monkeypatch):
    from shopeasy.evals import deploy_gate

    _, config = load_config()
    calls = []

    def run(module, args, _):
        assert module == "shopeasy.evals.branching"
        calls.append(args)
        return deploy_gate.REPO_ROOT / f"sim-{len(calls)}"

    monkeypatch.setattr(deploy_gate, "_run", run)
    assert deploy_gate.run_eval_set(config) == ["sim-1"]
    assert len(calls) == 1
    for args in calls:
        assert args[args.index("--ids") + 1].split(",") == deploy_gate.replay_ids(config)
