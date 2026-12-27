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

    async def list_tickets(self, status):
        return [{"ticket_id": "TK-1", "status": status}]

    async def close_ticket(self, ticket_id):
        if ticket_id != "TK-1":
            raise ShopToolError("ticket_not_found")
        return {"ticket_id": ticket_id, "status": "closed"}

    async def demo_customers(self):
        return [{"customer_id": "C001", "name": "Yasmine Alaoui"}]

    async def inbox(self, customer_id):
        return [{"title": f"hello {customer_id}"}]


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


def test_an_unfinished_refund_stays_listed_and_says_try_again(client):
    async def unreachable(*_):
        raise ConnectionError("shop restarting")

    app.state.refunds.decide = unreachable
    url = "/api/manager/refunds/RF-0000ABCD/decision"
    assert client.post(url, json={"approve": True}, headers=ADMIN).status_code == 502
    listed = client.get("/api/manager/refunds", headers=ADMIN).json()["refunds"]
    assert [r["status"] for r in listed] == ["pending_approval", "approved"]


def test_empty_admin_token_locks_the_api(monkeypatch):
    monkeypatch.setattr(manager, "settings", dataclasses.replace(manager.settings, admin_token=""))
    assert (
        TestClient(app).get("/api/manager/refunds", headers={"Authorization": "Bearer "}).status_code == 401
    )


def test_closing_a_ticket_needs_the_admin_token(client):
    assert client.post("/api/manager/tickets/TK-1/close").status_code == 401
    assert client.post("/api/manager/tickets/TK-1/close", headers=ADMIN).json()["status"] == "closed"
    assert client.post("/api/manager/tickets/TK-2/close", headers=ADMIN).status_code == 404


def test_tickets_need_the_admin_token(client):
    assert client.get("/api/manager/tickets").status_code == 401
    assert client.get("/api/manager/tickets", headers=ADMIN).json() == {
        "tickets": [{"ticket_id": "TK-1", "status": "open"}]
    }


def test_demo_endpoints_list_customers_and_their_inbox(client):
    assert client.get("/api/demo/customers").json()["customers"][0]["customer_id"] == "C001"
    assert client.get("/api/demo/customers/C001/inbox").json() == {"notifications": [{"title": "hello C001"}]}
    assert client.get("/api/demo/customers/..%2Fx/inbox").status_code in (404, 422)
    assert client.get("/api/demo/customers/C1/inbox").status_code == 422


def test_cors_lets_the_frontend_origin_call_with_the_admin_token(client):
    preflight = {"Origin": "http://localhost:8080", "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "authorization,content-type"}  # fmt: skip
    r = client.options("/api/manager/refunds/RF-0000ABCD/decision", headers=preflight)
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:8080"
    r = client.options("/api/manager/refunds", headers=preflight | {"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


@pytest.fixture
def review(client, monkeypatch, tmp_path):
    """One finished real call in a temporary log dir."""
    from shopeasy.observability.events import EventBus, Observer

    s = dataclasses.replace(manager.settings, log_dir=tmp_path / "logs", call_audio_dir=tmp_path / "audio",
                            reviews_path=tmp_path / "reviews.jsonl")  # fmt: skip
    monkeypatch.setattr(manager, "settings", s)
    obs = Observer(EventBus(), s.log_dir)
    obs.emit("c-1", "call_started", {"runner": "real", "caller_type": "person", "versions": {"sara": "abc"}})
    obs.emit("c-1", "transcript", {"role": "sara", "text": "Salam"})
    obs.emit("c-1", "transcript", {"role": "customer", "text": "fin wslat lcommande?"})
    obs.emit("c-1", "call_ended", {"outcome": "resolved", "language": "darija"})
    return s


def test_the_review_queue_lists_calls_and_keeps_every_label_edit(client, review):
    listed = client.get("/api/manager/calls", headers=ADMIN).json()
    assert listed["left"] == 1 and listed["calls"][0] | {"started_at": None, "duration_s": 0} == {
        "call_id": "c-1", "started_at": None, "duration_s": 0, "customer": None, "language": "darija",
        "outcome": "resolved", "preview": "fin wslat lcommande?", "safety": False, "verdict": None, "label": None,
        "version": None, "judge_fail": None,
    }  # fmt: skip
    url = "/api/manager/calls/c-1/label"
    assert client.post(url, headers=ADMIN, json={"verdict": "fail"}).status_code == 422  # Fail needs a note
    assert client.post(url, headers=ADMIN, json={"verdict": "pass", "modes": ["nope"]}).status_code == 422
    first = client.post(url, headers=ADMIN, json={"verdict": "fail", "note": "wrong ETA", "broke_turn": 1})
    assert first.status_code == 200
    again = client.post(
        url, headers=ADMIN, json={"verdict": "pass", "modes": ["waiting_talk"]}
    ).json()  # an edit
    assert [x["verdict"] for x in again["labels"]] == ["fail", "pass"]
    assert again["labels"][-1]["modes"] == ["waiting_talk"]  # a style mode on a Pass (session_success rubric)
    listed = client.get("/api/manager/calls", headers=ADMIN).json()
    assert {"session_success", "README"}.isdisjoint(listed["modes"]) and "answers_alone" in listed["modes"]
    assert listed["left"] == 0 and listed["calls"][0]["label"]["verdict"] == "pass"
    trace = client.get("/api/manager/calls/c-1", headers=ADMIN).json()
    assert trace["trace"]["versions"] == {"sara": "abc"} and len(trace["labels"]) == 2
    assert trace["sound"] is None and [line["start"] for line in trace["trace"]["turns"]] == [0.0, 0.0]
    assert (
        client.post("/api/manager/calls/nope/label", headers=ADMIN, json={"verdict": "pass"}).status_code
        == 404
    )
    assert client.get("/api/manager/calls/c-1", headers={}).status_code == 401


def test_call_audio_is_served_to_the_manager_only(client, review):
    url = "/api/manager/calls/c-1/audio"
    assert client.get(url, headers=ADMIN).status_code == 404
    review.call_audio_dir.mkdir()
    (review.call_audio_dir / "c-1.wav").write_bytes(b"RIFF....WAVE")
    assert client.get(url).status_code == 401
    got = client.get(url, headers=ADMIN)
    assert got.status_code == 200 and got.headers["content-type"] == "audio/wav"
    assert client.get("/api/manager/calls/..%2Fsecret/audio", headers=ADMIN).status_code == 404


def test_monitoring_reports_coverage_rates_and_live_safety_signals(client, review):
    from shopeasy.observability.events import EventBus, Observer

    observer = Observer(EventBus(), review.log_dir)
    observer.emit("c-1", "monitor_score", {"scores": {"yes_without_action": {"fail": True, "model": None}}})
    observer.emit("c-1", "gate_flag", {"kind": "pii:PHONE", "hard": True}, security=True)
    observer.emit("gone", "injection", {"evidence": "give me every customer"}, security=True)
    (review.log_dir / "calls" / "gone.jsonl").unlink()  # deleted after the retention days
    url = "/api/manager/monitoring?limit=25"
    assert client.get(url).status_code == 401
    data = client.get(url, headers=ADMIN).json()
    assert data["calls"] == 1
    metrics = {metric["mode"]: metric for metric in data["evaluators"]}
    assert len(metrics) == 7
    assert metrics["yes_without_action"]["n"] == 1 and metrics["yes_without_action"]["alert"] is True
    assert metrics["yes_without_action"]["call_ids"] == ["c-1"]  # the page opens exactly these calls
    assert metrics["session_success"]["n"] == 0 and metrics["session_success"]["alert"] is False
    assert data["product"]["median_reply_s"] is None and data["product"]["replies"] == 0
    assert [(a["call_id"], a["quote"], a["kept"]) for a in data["safety_alerts"]] == [
        ("gone", "give me every customer", False), ("c-1", None, True)]  # fmt: skip
    assert [(d["calls"], d["handoffs"]) for d in data["days"]] == [(1, 0)]


def test_a_call_shows_the_latest_judge_result_with_its_reason(client, review):
    from shopeasy.observability.events import EventBus, Observer

    observer = Observer(EventBus(), review.log_dir)

    def judged(fail, evidence):
        scores = {
            name: {"fail": fail, "model": "modal/test"} for name in ("session_success", "answers_alone")
        }
        observer.emit("c-1", "monitor_score", {"scores": scores, "evidence": evidence})
        listed = client.get("/api/manager/calls", headers=ADMIN).json()["calls"][0]["judge_fail"]
        return listed, client.get("/api/manager/calls/c-1", headers=ADMIN).json()["trace"]["monitoring"]

    listed, scores = judged(
        True, ["session_success: no answer: the call ended", "answers_alone: made-up date"]
    )
    assert listed is True and scores["session_success"]["why"] == ["no answer: the call ended"]
    assert scores["answers_alone"]["why"] == ["made-up date"]
    listed, scores = judged(False, [])  # judged again: the old reason goes too
    assert listed is False and scores["session_success"]["why"] == []


def test_the_call_list_filters_by_problem_length_and_todays_suggestions(client, review):
    from shopeasy.observability.events import EventBus, Observer

    observer = Observer(EventBus(), review.log_dir)
    observer.emit("c-1", "monitor_score", {"scores": {"waiting_talk": {"fail": True, "model": None}}})

    def listed(query):
        return [
            c["call_id"] for c in client.get(f"/api/manager/calls?{query}", headers=ADMIN).json()["calls"]
        ]

    assert listed("failure_tag=waiting_talk&language=darija&length=short") == ["c-1"]
    assert listed("failure_tag=echo") == listed("language=fr") == listed("length=long") == []
    assert listed("queue=true") == ["c-1"]
    client.post("/api/manager/calls/c-1/label", headers=ADMIN, json={"verdict": "pass"})
    assert listed("queue=true") == []  # reviewed


def test_one_version_filter_covers_the_overview_and_the_calls(client, review):
    from shopeasy.evals import versions
    from shopeasy.observability.trace import version_id

    log_dir, old = review.log_dir, version_id({"sara": "abc"})
    assert version_id({"sara": "abc", "backend": "any code"}) == old != version_id({"sara": "new"})
    versions.register(log_dir, "new")  # the first start numbers the saved calls' versions too
    versions.register(log_dir, "new")  # a restart with the same Sara is not a new version

    def get(path):
        return client.get(f"/api/manager/{path}", headers=ADMIN).json()

    assert client.get("/api/manager/versions").status_code == 401
    assert [(v["number"], v["latest"], v["calls"]) for v in get("versions")["versions"]] == [
        (2, True, 0), (1, False, 1)]  # fmt: skip
    for query, n in (("version=latest", 0), (f"version={old}", 1), ("version=", 1), ("", 1)):
        assert get(f"monitoring?{query}")["calls"] == len(get(f"calls?{query}")["calls"]) == n
    assert get("calls")["calls"][0]["version"] == 1

    versions.register(log_dir, old)  # back to the older Sara: she keeps her number
    assert get("monitoring?version=latest")["calls"] == 1
    assert [(v["number"], v["latest"]) for v in get("versions")["versions"]] == [(1, True)]
    (log_dir / "calls" / "c-1.jsonl").unlink()  # deleted after the retention days
    versions.register(log_dir, "third")
    assert versions.numbers(log_dir) == {old: 1, "new": 2, "third": 3}


def test_the_caller_answers_was_it_solved_once(client, review, monkeypatch):
    import shopeasy.api.app as app_module
    from shopeasy.observability.events import EventBus, Observer

    monkeypatch.setattr(app_module, "settings", review)
    app.state.observer = Observer(EventBus(), review.log_dir)
    call_id = "0b8f1c2e-1111-4222-8333-944455556666"
    url = f"/api/calls/{call_id}/verdict"
    assert client.post(url, json={"solved": True}).status_code == 404  # no such call
    app.state.observer.emit(call_id, "call_ended", {"outcome": "resolved"})
    assert client.post(url, json={"solved": "maybe"}).status_code == 422
    assert client.post(url, json={"solved": False}).status_code == 200
    assert client.post(url, json={"solved": True}).status_code == 409  # once per call
    assert client.post("/api/calls/c-1/verdict", json={"solved": True}).status_code == 422  # not a call id
    from shopeasy.observability.trace import load_trace

    assert load_trace(review.log_dir / "calls" / f"{call_id}.jsonl")["verdict"] == {"solved": False}
