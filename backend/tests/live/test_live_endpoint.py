"""The /live WebSocket builds one call per connection (state, tools, Sara, runner) and ends it (free)."""

import base64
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


def test_one_call_per_connection_greets_and_is_recorded(tmp_path, monkeypatch):
    saved = []

    async def persist(state):
        saved.append(state.record())

    rt = app_module.Runtime()
    rt.session_service, rt.store, rt.gate = InMemorySessionService(), CallStore(persist), GATE
    rt.observer, rt.limits = Observer(EventBus(), tmp_path, mask=lambda t: GATE.mask(t)[0]), LIMITS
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

    with TestClient(app).websocket_connect("/live") as ws:  # no lifespan: the runtime above is used
        while not ((m := ws.receive_json())["type"] == "output_transcript" and not m["partial"]):
            pass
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

    # privacy (ARCHITECTURE §8): transcripts are logged masked; the audio goes to its own WAV only (plan 12.5)
    audio_dir = app_module.settings.call_audio_dir
    (wav,) = audio_dir.glob("*.wav")
    with wave.open(str(wav)) as w:
        assert w.getnchannels() == 2 and w.readframes(w.getnframes())  # caller left, Sara right
    files = [p for p in tmp_path.rglob("*") if p.is_file() and audio_dir not in p.parents]
    assert files and all(p.suffix == ".jsonl" for p in files)
    logged = "".join(p.read_text() for p in files)
    # The privacy mask can match a digit sequence in a randomly generated filename.
    masked_name, _ = GATE.mask(wav.name)
    assert f'"file":"{masked_name}"' in logged
    assert AUDIO_B64 not in logged and "0612345678" not in logged
    roles = [json.loads(x)["data"]["role"] for x in logged.splitlines() if '"transcript"' in x]
    assert roles[:3] == ["sara", "customer", "sara"]
    events = [json.loads(line) for line in logged.splitlines()]
    [first_frame] = [event for event in events if event["kind"] == "caller_audio_started"]
    assert first_frame["data"]["during_greeting"] is True
    assert sum(event["kind"] == "greeting_sent" for event in events) == 1
    assert sum(event["kind"] == "greeting_interrupted" for event in events) == 1
