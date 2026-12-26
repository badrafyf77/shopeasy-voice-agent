import json
from datetime import UTC, datetime, timedelta

import pytest
from shopeasy.evals import measure, monitoring, monitoring_judges
from shopeasy.observability.events import Event, EventBus, Observer
from shopeasy.observability.trace import load_trace


def write_call(log_dir, call_id, *, runner="real", ended=True):
    start = datetime(2026, 12, 11, tzinfo=UTC)
    events = [
        Event(
            call_id=call_id, kind="call_started", at=start, data={"runner": runner, "caller_type": "person"}
        ),
        Event(
            call_id=call_id, kind="transcript", at=start, data={"role": "customer", "text": "Where is it?"}
        ),
    ]
    if ended:
        events.append(Event(call_id=call_id, kind="call_ended", at=start + timedelta(seconds=12),
                            data={"outcome": "hung_up", "language": "en"}))  # fmt: skip
    path = log_dir / "calls" / f"{call_id}.jsonl"
    path.write_text("".join(event.model_dump_json() + "\n" for event in events))
    return path


async def test_scores_completed_real_calls_once_and_keeps_call_duration(tmp_path):
    worker = monitoring.Worker(tmp_path, Observer(EventBus(), tmp_path))
    real = write_call(tmp_path, "real")
    active = write_call(tmp_path, "active", ended=False)
    synthetic = write_call(tmp_path, "synthetic", runner="live-typed")

    await worker.score()
    await worker.score()
    trace = load_trace(real)
    assert set(trace["monitoring"]) == {*measure.CODE, "stage checks"}
    assert all(score["fail"] is False for score in trace["monitoring"].values())
    assert trace["duration_s"] == 12
    assert sum(json.loads(line)["kind"] == "monitor_score" for line in real.read_text().splitlines()) == 1
    assert load_trace(active)["monitoring"] == load_trace(synthetic)["monitoring"] == {}


async def test_judges_batch_completed_calls_and_retry_only_missing_modes(tmp_path, monkeypatch):
    worker = monitoring.Worker(tmp_path, Observer(EventBus(), tmp_path), judges=("session_success",))
    paths = [write_call(tmp_path, cid) for cid in ("call-a", "call-b")]
    attempts = []
    model = "modal/test"

    async def evaluate(name, traces):
        attempts.append((name, tuple(t["call_id"] for t in traces)))
        if len(attempts) == 1:
            raise RuntimeError("temporary error")
        return {"call-a": {"fail": False, "model": model}, "call-b": {"fail": True, "model": model}}, []

    monkeypatch.setattr(monitoring_judges, "score", evaluate)
    monkeypatch.setattr(monitoring_judges, "models", lambda: {"session_success": model})
    await worker.score()
    assert all("session_success" not in load_trace(path)["monitoring"] for path in paths)
    await worker.score()
    await worker.score()
    assert attempts == [("session_success", ("call-a", "call-b"))] * 2
    assert load_trace(paths[1])["monitoring"]["session_success"]["fail"] is True


async def test_session_judge_scores_a_separate_directory_without_frozen_review_files(tmp_path, monkeypatch):
    monkeypatch.setattr(measure, "SPLITS", tmp_path / "missing-development-split.json")
    monkeypatch.setenv("SHOPEASY_REVIEWS_PATH", str(tmp_path / "missing-reviews.jsonl"))
    monkeypatch.setattr(monitoring_judges, "models", lambda: {"session_success": "modal/test"})
    monkeypatch.setattr(measure, "_lm", lambda *_: object())

    async def judge_call(module, lm, examples, item, semaphore):
        assert examples == "(none)"
        assert "Where is it?" in item["text"]
        return {"id": item["id"], "fail": True, "why": "No answer."}

    monkeypatch.setattr(measure, "_judge_politely", judge_call)
    worker = monitoring.Worker(tmp_path, Observer(EventBus(), tmp_path), judges=("session_success",))
    path = write_call(tmp_path, "isolated")
    await worker.score()
    assert load_trace(path)["monitoring"]["session_success"]["fail"] is True


def test_latest_session_review_can_defer_an_earlier_binary_verdict(tmp_path):
    from shopeasy.evals.modes.session_success import items

    (tmp_path / "calls").mkdir()
    write_call(tmp_path, "example")
    reviews = tmp_path / "reviews.jsonl"
    reviews.write_text(
        '{"call_id": "example", "verdict": "pass"}\n{"call_id": "example", "verdict": "defer"}\n'
    )
    assert items(log_dir=tmp_path, reviews_path=reviews) == []


def test_monitoring_rejects_non_modal_judges(monkeypatch):
    monkeypatch.setenv("MODAL_JUDGE_MODEL", "openai/test")
    with pytest.raises(ValueError, match="Modal"):
        monitoring_judges.models()


def test_monitoring_uses_standard_deepseek_for_every_mode(monkeypatch):
    model = "deepseek-ai/DeepSeek-V4.1-Flash-1214"
    monkeypatch.setenv("MODAL_JUDGE_MODEL", model)
    assert monitoring_judges.models() == dict.fromkeys(monitoring_judges.MODES, f"modal/{model}")


def test_fresh_reviews_leave_the_calibration_split_frozen(tmp_path, monkeypatch):
    path = tmp_path / "splits.json"
    path.write_text(json.dumps({"session_success": {"groups": {"original": "test"}}}))
    monkeypatch.setattr(measure, "SPLITS", path)
    original = {"group": "original", "label": True}

    class Mode:
        @staticmethod
        def items():
            return [original, {"group": "new", "label": False}]

    monkeypatch.setattr(measure, "mode", lambda _: Mode())
    assert monitoring_judges.frozen_items("session_success") == {"test": [original]}


def test_model_scores_only_alert_with_matching_held_out_calibration(monkeypatch):
    model = "modal/test"
    monkeypatch.setattr(monitoring_judges, "models", lambda: {"session_success": model})
    traces = [{"monitoring": {"session_success": {"fail": True, "model": model, "prompt": "v1"}}}]
    assert monitoring._metric("session_success", traces, 0.5, {})["alert"] is False
    info = {"model": model, "prompt": "v1", "passes": 5, "fails": 5, "tpr": 1, "tnr": 1,
            "pairs": [(False, False)] * 5 + [(True, True)] * 5}  # fmt: skip
    assert not monitoring._metric("session_success", traces, 0.5, {"session_success": {model: info}})["alert"]
    info.update(independent=True, passes=30, fails=30, pairs=info["pairs"] * 6)
    assert monitoring._metric("session_success", traces, 0.5, {"session_success": {model: info}})["alert"]


def test_calibration_rejects_development_and_unreviewed_examples(tmp_path):
    folder = tmp_path / "holdout"
    folder.mkdir()
    path = folder / "session_success.jsonl"
    for cid, adjudicated in [("7e2f89f9-example", True), ("new-call", False)]:
        path.write_text(
            json.dumps({"call_id": cid, "family": "one", "fail": False, "adjudicated": adjudicated})
        )
        with pytest.raises(ValueError, match="overlapping"):
            monitoring_judges.holdout(tmp_path, "session_success", {})


def test_calibration_accepts_typed_calls_but_not_calls_without_sara(tmp_path):
    (tmp_path / "calls").mkdir()
    (tmp_path / "holdout").mkdir()
    rows = []
    for n in range(60):
        path = write_call(tmp_path, f"typed-{n}", runner="live-typed")
        events = [json.loads(line) for line in path.read_text().splitlines()]
        events[0]["data"]["versions"] = {"backend": "one"}
        events[1]["data"]["text"] = f"Where is order {n}?"
        path.write_text("".join(json.dumps(event) + "\n" for event in events))
        rows.append({"call_id": f"typed-{n}", "family": f"f{n}", "adjudicated": True, "fail": n < 30})
    (tmp_path / "holdout" / "session_success.jsonl").write_text("\n".join(map(json.dumps, rows)))
    items = monitoring_judges.holdout(tmp_path, "session_success", {})
    assert {item["runner"] for item in items} == {"live-typed"}

    # a typed exam call may live beside its labels, out of the real calls
    (tmp_path / "holdout" / "calls").mkdir()
    path = path.rename(tmp_path / "holdout" / "calls" / path.name)
    assert len(monitoring_judges.holdout(tmp_path, "session_success", {})) == 60

    path.write_text(path.read_text().replace("live-typed", "brain-text"))
    with pytest.raises(ValueError, match="real or typed"):
        monitoring_judges.holdout(tmp_path, "session_success", {})


def test_judge_effort_is_pinned_and_part_of_the_calibrated_prompt(monkeypatch):
    before = monitoring_judges.prompt("session_success", {})[2]
    monkeypatch.setattr(measure, "effort", lambda: "other")
    assert monitoring_judges.prompt("session_success", {})[2] != before


def test_new_development_splits_do_not_share_darija_source_calls():
    import yaml
    from shopeasy.evals.modes import judge

    splits = json.loads(measure.SPLITS.read_text())
    assert set(splits["session_success"]["groups"].values()) == {"dev"}
    assert not judge.quoted("session_success")
    assert judge.shots([{"label": True, "text": "example"}], 0) == "(none)"
    groups = splits["darija_unnatural"]["groups"]
    calls = {}
    for row in yaml.safe_load((measure.REPO_ROOT / "evals/agreement/round-1/items.yaml").read_text())[
        "items"
    ]:
        if row["id"] in groups:
            part = groups[row["id"]]
            assert calls.setdefault(row["source"].split("#")[0], part) == part


def test_zero_budget_alerts_only_on_a_current_flag():
    score = {"fail": True, "model": None, "version": 2}
    calls = [{"monitoring": {"stage checks": score}}]
    assert not monitoring._metric("stage checks", calls, 0, {})["alert"]
    score.update(fail=False, version=3)
    assert not monitoring._metric("stage checks", calls, 0, {})["alert"]
    score["fail"] = True
    assert monitoring._metric("stage checks", calls, 0, {})["alert"]


def test_calls_per_day_keep_quiet_days():
    def call(at, outcome="hung_up"):
        return {"started_at": at, "ended": {"outcome": outcome}}

    assert monitoring._days([]) == []
    rows = monitoring._days([call("2026-12-09T12:00:00+00:00"), call("2026-12-11T10:00:00+00:00", "handoff")])
    assert [(r["day"], r["calls"], r["handoffs"]) for r in rows] == [
        ("2026-12-09", 1, 0), ("2026-12-10", 0, 0), ("2026-12-11", 1, 1)]  # fmt: skip
    old = [call("2026-11-01T10:00:00+00:00"), call("2026-12-11T10:00:00+00:00")]
    assert len(monitoring._days(old)) == monitoring.CHART_DAYS


def test_a_false_positive_on_a_passing_call_counts_against_the_guardrail():
    trace = {"call_id": "c-1", "steps": [{"kind": "gate_flag", "data": {"kind": "length"}}]}
    label = {"verdict": "pass", "guardrails": {"output_gate": "false_positive"}}
    gate = monitoring.guardrails([trace], {"c-1": [label]})[0]
    assert gate["rate"] == 1 and gate["false_positives"] == 1
