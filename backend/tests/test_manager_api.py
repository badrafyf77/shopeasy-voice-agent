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
