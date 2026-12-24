import dataclasses
import json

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

    assert client.get("/api/dev/clips").status_code == 401
    (tmp_path / "order-darija-04-t0.wav").write_bytes(wav)
    clips = {c["name"]: c for c in client.get("/api/dev/clips", headers=ADMIN).json()["clips"]}
    assert len(clips) == 36
    assert clips["order-darija-04-t0"]["recorded"] and clips["order-darija-04-t0"]["noisy"]
    assert not clips["order-darija-04-t1"]["recorded"]


def test_closing_a_ticket_needs_the_admin_token(client):
    assert client.post("/api/manager/tickets/TK-1/close").status_code == 401
    assert client.post("/api/manager/tickets/TK-1/close", headers=ADMIN).json()["status"] == "closed"
    assert client.post("/api/manager/tickets/TK-2/close", headers=ADMIN).status_code == 404


def test_tickets_need_the_admin_token(client):
    assert client.get("/api/manager/tickets").status_code == 401
    assert client.get("/api/manager/tickets", headers=ADMIN).json() == {
        "tickets": [{"ticket_id": "TK-1", "status": "open"}]
    }


def _run(root, name, summary, **meta):
    (root / name).mkdir()
    (root / name / "summary.json").write_text(json.dumps(meta | {"summary": summary}))


def test_eval_scores_list_the_latest_runs_of_each_kind(client, monkeypatch, tmp_path):
    monkeypatch.setattr(manager, "settings", dataclasses.replace(manager.settings, reports_dir=tmp_path))
    total = {"all": {"n": 26, "score": 0.868, "hard_fails": 1, "p50_s": 4.28, "p95_s": 6.4}}
    _run(
        tmp_path,
        "20261205-132707",
        total,
        model="openai/gpt-6-luna",
        splits="val,test",
        git="06c2dce",
        cost=0.11,
    )
    _run(tmp_path, "20261206-010302", total, model="openai/gpt-6-luna", splits="test", git="a839dd1")
    _run(tmp_path, "live-20261206-010826-gemini-4-live", total, model="gemini-4-live", splits="test")
    _run(tmp_path, "sim-20261205-234720-gemini-4-live", {}, model="gemini-4-live")  # not a scored run
    (tmp_path / "live-20261206-011335-gemini-4-live").mkdir()  # an unfinished run: no summary yet
    (tmp_path / "attacks-20261206-012029.md").write_text("# report")

    assert client.get("/api/manager/evals").status_code == 401
    body = client.get("/api/manager/evals?limit=1", headers=ADMIN).json()
    assert [r["run"] for r in body["brain"]] == ["20261206-010302"]
    assert body["brain"][0] | {} == {
        "run": "20261206-010302", "model": "openai/gpt-6-luna", "splits": "test", "git": "a839dd1",
        "cost": None, "n": 26, "score": 0.868, "hard_fails": 1, "p50_s": 4.28, "p95_s": 6.4,
    }  # fmt: skip
    assert [r["run"] for r in body["live"]] == ["live-20261206-010826-gemini-4-live"]
    assert len(client.get("/api/manager/evals", headers=ADMIN).json()["brain"]) == 2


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
    assert listed["left"] == 1 and listed["calls"][0] | {"started_at": None} == {
        "call_id": "c-1", "started_at": None, "duration_s": listed["calls"][0]["duration_s"], "runner": "real",
        "caller_type": "person", "customer": None, "language": "darija", "outcome": "resolved", "turns": 1,
        "flags": 0, "verdict": None, "audio": False, "cost_usd": 0, "label": None,
        "versions": {"sara": "abc"}, "judge_disagrees": False, "sample": None,
    }  # fmt: skip
    url = "/api/manager/calls/c-1/label"
    assert client.post(url, headers=ADMIN, json={"verdict": "fail"}).status_code == 422  # Fail needs a note
    assert client.post(url, headers=ADMIN, json={"verdict": "pass", "broke_state": "Nope"}).status_code == 422
    assert client.post(url, headers=ADMIN, json={"verdict": "pass", "modes": ["nope"]}).status_code == 422
    first = client.post(url, headers=ADMIN, json={"verdict": "fail", "note": "wrong ETA", "broke_turn": 1,
                                                  "broke_state": "Relay"})  # fmt: skip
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
    observer.emit("c-1", "caller_verdict", {"solved": False})
    observer.emit("c-1", "gate_flag", {"kind": "pii:PHONE", "hard": True}, security=True)
    url = "/api/manager/monitoring?limit=25"
    assert client.get(url).status_code == 401
    data = client.get(url, headers=ADMIN).json()
    assert data["calls"] == 1
    metrics = {metric["mode"]: metric for metric in data["evaluators"]}
    assert len(metrics) == 7
    assert metrics["yes_without_action"]["n"] == 1 and metrics["yes_without_action"]["alert"] is True
    assert metrics["session_success"]["n"] == 0 and metrics["session_success"]["alert"] is False
    assert data["product"]["caller_verdicts"] == {"yes": 0, "no": 1}
    assert data["safety_alerts"][0]["call_id"] == "c-1"


def test_review_actions_and_disagreement_filter(client, review):
    from shopeasy.observability.events import EventBus, Observer

    observer = Observer(EventBus(), review.log_dir)
    observer.emit(
        "c-1", "monitor_score", {"scores": {"session_success": {"fail": True, "model": "modal/test"}}}
    )
    observer.emit("c-1", "gate_flag", {"kind": "length", "hard": False})
    base = "/api/manager/calls/c-1"
    action_url = base + "/actions"
    assert client.post(action_url, headers=ADMIN, json={"action": "judge"}).status_code == 409
    assert client.post(action_url, headers=ADMIN, json={"action": "eval_bug"}).status_code == 422
    assert client.get("/api/manager/calls?queue=true", headers=ADMIN).json()["calls"][0]["call_id"] == "c-1"
    label = {"verdict": "pass", "guardrails": {"output_gate": "false_positive"}}
    assert client.post(base + "/label", headers=ADMIN, json=label).status_code == 200
    assert client.get("/api/manager/calls?queue=true", headers=ADMIN).json()["calls"] == []
    filtered = client.get("/api/manager/calls?disagreement=true&language=darija&version=abc", headers=ADMIN)
    assert filtered.json()["calls"][0]["judge_disagrees"]
    first = client.post(action_url, headers=ADMIN, json={"action": "judge"}).json()["action"]
    again = client.post(action_url, headers=ADMIN, json={"action": "judge"}).json()["action"]
    assert first == again and first["split"] == "train"
    assert client.get(base, headers=ADMIN).json()["actions"] == [first]
    data = client.get("/api/manager/monitoring", headers=ADMIN).json()
    output_gate = next(row for row in data["guardrails"] if row["name"] == "output_gate")
    assert output_gate["rate"] == 1 and output_gate["false_positives"] == 1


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


def test_darija_agreement_pass_one_shows_the_draft_and_pass_two_waits_a_week(client, monkeypatch, tmp_path):
    from shopeasy.evals import agreement

    monkeypatch.setattr(agreement, "AGREEMENT", tmp_path)
    (tmp_path / "round-1").mkdir()
    (tmp_path / "round-1" / "items.yaml").write_text(
        "items:\n- {id: i01, source: c#1, stratum: other, caller: سلام, sara: واش نتا هو سلمى؟}\n"
    )
    draft = {"id": "i01", "wrong_language": False, "darija_unnatural": True, "rewrite": "واش معايا سلمى؟"}
    (tmp_path / "round-1" / "claude.jsonl").write_text(json.dumps(draft, ensure_ascii=False) + "\n")
    url = "/api/manager/agreement/1"
    first = client.get(f"{url}/1", headers=ADMIN).json()
    assert first["drafts"]["i01"]["rewrite"] == "واش معايا سلمى؟" and first["labels"] == {}
    assert client.get(f"{url}/2", headers=ADMIN).status_code == 409  # pass 1 not finished
    body = {
        "wrong_language": False,
        "darija_unnatural": True,
        "reason": "",
        "rewrite": "واش معايا سلمى عافاك؟",
    }
    assert client.post(f"{url}/1/i09", headers=ADMIN, json=body).status_code == 409  # no such item
    assert client.post(f"{url}/1/i01", headers=ADMIN, json=body).json()["done"] == 1
    assert client.get(f"{url}/1", headers=ADMIN).json()["labels"]["i01"]["rewrite"] == "واش معايا سلمى عافاك؟"
    r = client.get(f"{url}/2", headers=ADMIN)
    assert r.status_code == 409 and "a week after pass 1" in r.json()["detail"]
    assert client.get("/api/manager/agreement/7/1", headers=ADMIN).status_code == 404
    assert client.get(f"{url}/1").status_code == 401
