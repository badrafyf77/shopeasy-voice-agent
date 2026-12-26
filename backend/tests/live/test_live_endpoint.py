"""The /live WebSocket builds one call per connection (state, tools, Sara, runner) and ends it (free)."""

import base64
import contextlib
import dataclasses
import json
import wave

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from shopeasy.api import app as app_module
from shopeasy.core.state import CallStore
from shopeasy.evals.monitoring import Worker
from shopeasy.live.agent import GREETING_TEXT, create_live_agent
from shopeasy.live.fake_live import FakeLive
from shopeasy.observability.events import EventBus, Observer

from tests.core.test_live_tools import LIMITS, FakeBrain, FakeGateway
from tests.live.test_sara import GATE, sara_script

AUDIO_B64 = base64.b64encode(b"\x01\x02" * 800).decode()  # 50 ms of fake 16 kHz PCM


@pytest.fixture
def rt(tmp_path, monkeypatch):
    """The endpoint's runtime on a fake Live model. `rt.saved` is the shop's call record; `rt.shop_down(state)`
    says when writing it fails."""
    rt = app_module.Runtime()
    rt.saved, rt.shop_down = [], lambda state: False

    async def persist(state):
        if rt.shop_down(state):
            raise ConnectionError("shop server restarting")
        rt.saved.append(state.record())

    rt.session_service, rt.store, rt.gate = InMemorySessionService(), CallStore(persist), GATE
    rt.observer, rt.limits = (
        Observer(EventBus(), tmp_path, lambda t: GATE.mask(t)[0], GATE.mask_saved),
        LIMITS,
    )
    rt.monitoring = Worker(tmp_path, rt.observer)
    monkeypatch.setattr(app_module, "runtime", rt)
    monkeypatch.setattr(
        app_module,
        "create_live_agent",
        lambda tools, model: create_live_agent(tools, FakeLive(respond=sara_script)),
    )
    app = app_module.app
    app.state.gateway, app.state.brain, app.state.refunds = FakeGateway(), FakeBrain(), None
    app.state.summarizer = None
    return rt


def connect():
    return TestClient(app_module.app).websocket_connect("/live")  # no lifespan: the `rt` fixture is used


def greeting(ws):
    while not ((m := ws.receive_json())["type"] == "output_transcript" and not m["partial"]):
        pass
    return m


def hang_up(ws):
    ws.send_json({"type": "close"})
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            ws.receive_json()


def test_one_call_per_connection_greets_and_is_recorded(rt, tmp_path):
    saved = rt.saved
    with connect() as ws:
        m = greeting(ws)
        assert m["text"] == GREETING_TEXT
        ws.send_json({"type": "audio", "data": AUDIO_B64})  # the caller speaks
        ws.send_json({"type": "text", "text": "my number is 0612345678"})
        while not ((m := ws.receive_json())["type"] == "output_transcript" and not m["partial"]):
            pass
        ws.send_json({"type": "close"})
        with pytest.raises(WebSocketDisconnect):  # the server ends the call, then closes the socket
            while True:
                ws.receive_json()

    assert len(saved) == 2 and saved[-1]["outcome"] == "hung_up" and saved[-1]["ended_at"]
    assert rt.store.active() == []
    assert rt.monitoring.wake.is_set()

    # privacy (ARCHITECTURE §8): transcripts are logged masked, except phone numbers; the audio goes to its own WAV only
    audio_dir = app_module.settings.call_audio_dir
    (wav,) = audio_dir.glob("*.wav")
    with wave.open(str(wav)) as w:
        assert w.getnchannels() == 2 and w.readframes(w.getnframes())  # caller left, Sara right
    files = [p for p in tmp_path.rglob("*") if p.is_file() and audio_dir not in p.parents]
    assert files and all(p.suffix == ".jsonl" for p in files)
    logged = "".join(p.read_text() for p in files)
    # The privacy mask can match a digit sequence in a randomly generated filename.
    masked_name = GATE.mask_saved(wav.name)
    assert f'"file":"{masked_name}"' in logged
    assert AUDIO_B64 not in logged and "0612345678" in logged
    roles = [json.loads(x)["data"]["role"] for x in logged.splitlines() if '"transcript"' in x]
    assert roles[:3] == ["sara", "customer", "sara"]
    events = [json.loads(line) for line in logged.splitlines()]
    [first_frame] = [event for event in events if event["kind"] == "caller_audio_started"]
    assert first_frame["data"]["during_greeting"] is True
    assert sum(event["kind"] == "greeting_sent" for event in events) == 1
    assert sum(event["kind"] == "greeting_interrupted" for event in events) == 1


def test_a_failed_call_record_does_not_lose_the_rest_of_the_call(rt, tmp_path):
    """The shop server restarted while a caller hung up: the audio and the end of the log were never written."""
    rt.shop_down = lambda state: state.ended_at is not None
    with connect() as ws:
        greeting(ws)
        hang_up(ws)
    [log] = (tmp_path / "calls").glob("*.jsonl")
    kinds = [json.loads(line)["kind"] for line in log.read_text().splitlines()]
    assert kinds[-2:] == ["audio_saved", "call_ended"]
    assert list(app_module.settings.call_audio_dir.glob("*.wav")) and rt.monitoring.wake.is_set()


def test_one_call_too_many_hears_busy_and_every_ended_call_frees_its_place(rt):
    rt.limits = dataclasses.replace(LIMITS, max_active_calls=1)
    rt.shop_down = lambda state: True  # a call that cannot even start must not keep its place
    with pytest.raises(ConnectionError), connect() as ws:
        greeting(ws)
    rt.shop_down = lambda state: False
    with connect() as first:
        greeting(first)
        with connect() as second:
            assert second.receive_json() == {"type": "call_ended", "reason": "busy"}
            with pytest.raises(WebSocketDisconnect):
                second.receive_json()
        hang_up(first)
    with connect() as third:
        assert greeting(third)["text"] == GREETING_TEXT
        hang_up(third)
    assert rt.store.active() == []
