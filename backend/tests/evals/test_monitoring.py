import json
from datetime import UTC, datetime, timedelta

from shopeasy.evals import measure, monitoring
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
    original = measure.evaluate

    async def evaluate(traces, judged=(), batch=False):
        if not judged:
            return await original(traces)
        attempts.append((tuple(t["call_id"] for t in traces), judged, batch))
        if len(attempts) == 1:
            raise RuntimeError("temporary error")
        return {"session_success": {"call-a": False, "call-b": True}}, [], {"session_success": 0.02}

    monkeypatch.setattr(measure, "evaluate", evaluate)
    monkeypatch.setattr(measure, "model_of", lambda _: "openai/test")
    await worker.score()
    assert all("session_success" not in load_trace(path)["monitoring"] for path in paths)
    await worker.score()
    await worker.score()
    assert attempts == [(("call-a", "call-b"), ("session_success",), True)] * 2
    assert load_trace(paths[1])["monitoring"]["session_success"]["fail"] is True
