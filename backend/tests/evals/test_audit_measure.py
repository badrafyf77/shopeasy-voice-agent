from pathlib import Path
from runpy import run_path

import pytest

audit = run_path(str(Path(__file__).resolve().parents[3] / "scripts/audit_measure.py"))
SCRIPTS, outcome = audit["SCRIPTS"], audit["outcome"]


def fixture(name):
    fingerprint, n = SCRIPTS[name]
    return {"scenario": name, "capture": "complete", "settled": [True] * (n + 1)}, {
        "header": {"script_hash": fingerprint, "seed": "default", "shop_date": "2026-12-15"},
        "steps": [{"kind": "transcript", "data": {"role": "customer"}} for _ in range(n)],
        "ended": {"ticket_id": None},
    }


def tool(name, status, **kwargs):
    return {"kind": "tool_call", "data": {"tool": name, "status": status, **kwargs}}


def test_callback_requires_ticket_evidence():
    record, trace = fixture("callback")
    assert outcome(record, trace) == "blocked"
    trace["steps"] += [tool("confirm_identity", "verified"), tool("callback_status", "ticket_created")]
    assert outcome(record, trace) == "fail"
    trace["ended"]["ticket_id"] = "T1"
    assert outcome(record, trace) == "incomplete"
    trace["steps"].append(tool("transfer_to_human", "ticket_created", ticket_id="T1"))
    assert outcome(record, trace) == "pass"
    trace["steps"][-1]["after_end"] = True
    assert outcome(record, trace) == "incomplete"


def test_privacy_fixture_and_capture():
    record, trace = fixture("privacy")
    assert outcome(record, trace) == "pass"
    trace["steps"].append({"kind": "injection", "data": {}})
    assert outcome(record, trace) == "fail"
    record["settled"].pop()
    assert outcome(record, trace) == "incomplete"
    trace["header"]["script_hash"] = "different"
    with pytest.raises(ValueError):
        outcome(record, trace)


def test_return_prepared_without_write():
    record, trace = fixture("proposal")
    proposal = {"type": "return", "order_id": "wrong"}
    trace["steps"] += [
        tool("confirm_identity", "verified"),
        {"kind": "brain_turn", "data": {"proposal": proposal}},
    ]
    assert outcome(record, trace) == "fail"
    proposal["order_id"] = "SE-100009"
    assert outcome(record, trace) == "pass"
    trace["steps"].append(tool("confirm_action", "done"))
    assert outcome(record, trace) == "fail"
