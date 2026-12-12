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


def test_monitoring_rejects_non_modal_judges(monkeypatch):
    monkeypatch.setenv("SHOPEASY_MONITORING_SESSION_SUCCESS_MODEL", "openai/test")
    with pytest.raises(ValueError, match="Modal"):
        monitoring_judges.models()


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
    assert monitoring._metric("session_success", traces, 0.5, {"session_success": {model: info}})["alert"]
