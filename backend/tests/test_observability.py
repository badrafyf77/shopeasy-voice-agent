import asyncio
import json

import mlflow
from shopeasy.config import load_limits
from shopeasy.core.gate import OutputGate
from shopeasy.observability import events
from shopeasy.observability.events import EventBus, Observer, span

GATE = OutputGate.from_limits(load_limits(), known_names=["Alaoui"])


def mask(text):
    return GATE.mask(text)[0]


async def test_events_reach_subscribers_logs_and_security_log(tmp_path):
    bus = EventBus()
    obs = Observer(bus, tmp_path, mask)
    async with bus.subscribe("call-1") as q:
        obs.emit("call-1", "identity", {"status": "verified"})
        obs.emit("call-1", "transcript_flag", {"text": "call me on 0612345678, Mme Alaoui"}, security=True)
        obs.emit("call-2", "identity", {"status": "verified"})  # another call: not delivered here
        got = [await asyncio.wait_for(q.get(), 1) for _ in range(2)]
        assert q.empty()
    assert [e.kind for e in got] == ["identity", "transcript_flag"]

    lines = [json.loads(line) for line in (tmp_path / "calls" / "call-1.jsonl").read_text().splitlines()]
    assert [line["kind"] for line in lines] == ["identity", "transcript_flag"]
    text = lines[1]["data"]["text"]
    assert "0612345678" not in text and "Alaoui" not in text  # PII never written to disk
    assert len((tmp_path / "security.jsonl").read_text().splitlines()) == 1


async def test_slow_subscriber_drops_old_events_instead_of_blocking():
    bus = EventBus(queue_size=2)
    async with bus.subscribe("c") as q:
        for i in range(5):
            bus.publish(events.Event(call_id="c", kind=str(i)))
        assert [q.get_nowait().kind for _ in range(2)] == ["3", "4"]


def test_call_id_cannot_escape_the_log_dir(tmp_path):
    Observer(EventBus(), tmp_path).emit("../../etc/passwd", "x")
    assert [p.name for p in (tmp_path / "calls").iterdir()] == ["etcpasswd.jsonl"]


def test_spans_are_noops_until_tracing_is_enabled(tmp_path):
    with span("tool:verify_customer", status="verified") as s:
        assert s is None
    events.enable_tracing(f"sqlite:///{tmp_path}/mlflow.db", "test")
    try:
        with span("tool:verify_customer", status="verified", detail={"a": 1}):
            pass
        mlflow.flush_trace_async_logging()
        trace = mlflow.search_traces(return_type="list")[0]
        assert trace.data.spans[0].name == "tool:verify_customer"
        assert trace.data.spans[0].attributes["status"] == "verified"
    finally:
        events._tracing["on"] = False
