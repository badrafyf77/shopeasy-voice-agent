"""The /live WebSocket builds one call per connection (state, tools, Sara, runner) and ends it (free)."""

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from shopeasy.api import app as app_module
from shopeasy.core.state import CallStore
from shopeasy.live.agent import create_live_agent
from shopeasy.live.fake_live import FakeLive
from shopeasy.observability.events import EventBus, Observer

from tests.core.test_live_tools import LIMITS, FakeBrain, FakeGateway
from tests.live.test_sara import GATE, sara_script


def test_one_call_per_connection_greets_and_is_recorded(tmp_path, monkeypatch):
    saved = []

    async def persist(state):
        saved.append(state.record())

    rt = app_module.Runtime()
    rt.session_service, rt.store, rt.gate = InMemorySessionService(), CallStore(persist), GATE
    rt.observer, rt.limits = Observer(EventBus(), tmp_path), LIMITS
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
        assert m["text"].startswith("Salam, bonjour!")
        ws.send_json({"type": "close"})
        with pytest.raises(WebSocketDisconnect):  # the server ends the call, then closes the socket
            while True:
                ws.receive_json()

    assert len(saved) == 2 and saved[-1]["outcome"] == "hung_up" and saved[-1]["ended_at"]
    assert rt.store.active() == []
