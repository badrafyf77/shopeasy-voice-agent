import dataclasses

import pytest
import shopeasy.api.manager as manager
from fastapi.testclient import TestClient
from shopeasy.api.app import app
from shopeasy.core.gateway import ShopToolError
from shopeasy.core.refunds import RefundNotWaiting


class FakeGateway:
    async def list_refunds(self, status):
        return [{"refund_id": "RF-0000ABCD", "status": status}]


class FakeRefunds:
    def __init__(self):
        self.decisions = []

    async def decide(self, refund_id, approve, by):
        if refund_id == "RF-00000000":
            raise ShopToolError("refund_not_found")
        if self.decisions:
            raise RefundNotWaiting("already decided")
        self.decisions.append((refund_id, approve, by))
        return {"refund_id": refund_id, "status": "paid" if approve else "rejected"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        manager, "settings", dataclasses.replace(manager.settings, admin_token="admin-secret")
    )
    app.state.gateway, app.state.refunds = FakeGateway(), FakeRefunds()
    return TestClient(app)  # no `with`: the lifespan (Live, brain, MCP) does not start


ADMIN = {"Authorization": "Bearer admin-secret"}


def test_manager_endpoints_need_the_admin_token(client):
    assert client.get("/api/manager/refunds").status_code == 401
    assert client.get("/api/manager/refunds", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert (
        client.get("/api/manager/refunds", headers=ADMIN).json()["refunds"][0]["status"] == "pending_approval"
    )


def test_decision_resumes_the_workflow_once(client):
    url = "/api/manager/refunds/RF-0000ABCD/decision"
    assert client.post(url, json={"approve": True}, headers=ADMIN).json()["refund"]["status"] == "paid"
    assert app.state.refunds.decisions == [("RF-0000ABCD", True, "manager")]
    assert client.post(url, json={"approve": False}, headers=ADMIN).status_code == 409
    assert (
        client.post(
            "/api/manager/refunds/RF-00000000/decision", json={"approve": True}, headers=ADMIN
        ).status_code
        == 404
    )
    assert (
        client.post("/api/manager/refunds/../etc/decision", json={"approve": True}, headers=ADMIN).status_code
        == 404
    )
    assert (
        client.post(
            "/api/manager/refunds/RF-X%20Y/decision", json={"approve": True}, headers=ADMIN
        ).status_code
        == 422
    )
    seeded = client.post("/api/manager/refunds/RF-100012-1/decision", json={"approve": True}, headers=ADMIN)
    assert seeded.status_code == 409  # seed ids pass the pattern; this fake has already decided one


def test_empty_admin_token_locks_the_api(monkeypatch):
    monkeypatch.setattr(manager, "settings", dataclasses.replace(manager.settings, admin_token=""))
    assert (
        TestClient(app).get("/api/manager/refunds", headers={"Authorization": "Bearer "}).status_code == 401
    )


def test_security_events_newest_first_for_the_admin_only(client, monkeypatch, tmp_path):
    monkeypatch.setattr(manager, "settings", dataclasses.replace(manager.settings, log_dir=tmp_path))
    assert client.get("/api/manager/security-events", headers=ADMIN).json() == {"events": []}
    (tmp_path / "security.jsonl").write_text(
        '{"call_id": "c1", "kind": "injection", "data": {}, "at": "2026-12-01T10:00:00Z"}\n'
        '{"call_id": "c2", "kind": "gate_flag", "data": {}, "at": "2026-12-01T11:00:00Z"}\n'
    )
    assert client.get("/api/manager/security-events").status_code == 401
    events = client.get("/api/manager/security-events?limit=1", headers=ADMIN).json()["events"]
    assert [e["call_id"] for e in events] == ["c2"]


def test_dev_recording_is_off_by_default_and_saves_only_wav_when_on(client, monkeypatch, tmp_path):
    import shopeasy.api.dev as dev

    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 28
    url = "/api/dev/recordings/darija-01"
    assert client.put(url, content=wav, headers=ADMIN).status_code == 404  # off: no endpoint at all
    monkeypatch.setattr(
        dev, "settings", dataclasses.replace(dev.settings, dev_recording=True, audio_dir=tmp_path)
    )
    assert client.put(url, content=wav).status_code == 401
    assert client.put(url, content=b"not audio", headers=ADMIN).status_code == 415
    assert client.put("/api/dev/recordings/..%2Fescape", content=wav, headers=ADMIN).status_code in (404, 422)
    assert client.put(url, content=wav, headers=ADMIN).json() == {"saved": "darija-01.wav", "bytes": len(wav)}
    assert (tmp_path / "darija-01.wav").read_bytes() == wav
