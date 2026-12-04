"""Code side of Live's fast tools: unit tests with a fake gateway, then end to end through both MCP servers."""

import json

import pytest
from shopeasy.config import load_limits
from shopeasy.core.gateway import ShopGateway, ShopToolError
from shopeasy.core.limits import Limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.state import CallStore, ProposalRef
from shopeasy.observability.events import EventBus, Observer
from shopeasy.shop.service import Caller

from tests.mcp_harness import connected

LIMITS = Limits.from_config(load_limits())
PHONES = {"0612345678": ("C001", "Yasmine")}


class FakeGateway:
    def __init__(self):
        self.executed, self.tickets, self.fail_execute, self.fail_lookup = [], [], None, False

    async def find_customer(self, call_id, phone):
        if self.fail_lookup:
            raise ConnectionError("mcp down")
        return PHONES.get(phone)

    async def execute_proposal(self, call_id, customer_id, proposal_id, order_id):
        if self.fail_execute:
            raise self.fail_execute
        self.executed.append((customer_id, proposal_id, order_id))
        return {
            "proposal_id": proposal_id,
            "type": "cancellation",
            "order_id": order_id,
            "order_status": "cancelled",
        }

    async def create_ticket(self, call_id, customer_id, reason, summary):
        self.tickets.append((customer_id, reason, summary))
        return {
            "ticket_id": f"TK-{len(self.tickets)}",
            "callback": "A person will call you back within 24 hours.",
        }


@pytest.fixture
async def setup(tmp_path):
    saved = []

    async def persist(state):
        saved.append(state.record())

    store = CallStore(persist)
    state = await store.start("call-1")
    gw = FakeGateway()
    tools = CallTools(state, store, gw, LIMITS, Observer(EventBus(), tmp_path))
    return tools, gw, saved, tmp_path


def security_events(tmp_path):
    path = tmp_path / "security.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


async def verified(tools):
    await tools.verify_customer("06 12 34 56 78")
    await tools.confirm_identity(True)


# --- identity ------------------------------------------------------------------------------------


async def test_identity_happy_path_persists_the_verified_customer(setup):
    tools, _, saved, _ = setup
    assert await tools.verify_customer("06 12 34 56 78") == {
        "status": "confirm_name",
        "first_name": "Yasmine",
    }
    assert await tools.confirm_identity(True) == {"status": "verified", "first_name": "Yasmine"}
    assert tools.state.customer_id == "C001" and saved[-1]["customer_id"] == "C001"


async def test_three_failures_create_one_identity_ticket(setup):
    tools, gw, _, tmp_path = setup
    await tools.verify_customer("0699999999")
    await tools.verify_customer("0612345678")
    await tools.confirm_identity(False)
    out = await tools.verify_customer("0699999998")
    assert out["status"] == "handoff" and out["ticket_id"] == "TK-1" and out["callback"]
    assert (await tools.verify_customer("0612345678"))["ticket_id"] == "TK-1"  # no second ticket
    assert [t[:2] for t in gw.tickets] == [(None, "identity_failed")]
    assert tools.state.outcome == "handoff"
    assert [e["data"]["status"] for e in security_events(tmp_path)] == [
        "not_found",
        "not_confirmed",
        "handoff",
        "handoff",
    ]


async def test_lookup_failure_does_not_change_identity(setup):
    tools, gw, _, _ = setup
    gw.fail_lookup = True
    assert await tools.verify_customer("0612345678") == {"status": "technical_problem"}
    assert tools.state.identity.status == "anonymous" and tools.state.identity.failures == 0


# --- actions -------------------------------------------------------------------------------------

REF = ProposalRef(proposal_id="PR-AAAA1111", type="cancellation", order_id="SE-100005")


async def test_confirm_action_needs_a_verified_caller_and_a_known_proposal(setup):
    tools, gw, _, tmp_path = setup
    tools.register_proposal(REF)
    assert await tools.confirm_action("PR-AAAA1111", True) == {"status": "identity_not_verified"}
    await verified(tools)
    assert await tools.confirm_action("PR-MADEUP00", True) == {"status": "unknown_proposal"}
    assert security_events(tmp_path)[-1]["data"]["status"] == "unknown_proposal"
    assert gw.executed == []


async def test_customer_saying_no_drops_the_proposal(setup):
    tools, gw, _, _ = setup
    await verified(tools)
    tools.register_proposal(REF)
    assert await tools.confirm_action("pr-aaaa1111", False) == {"status": "not_confirmed_by_customer"}
    assert tools.state.open_proposals == {} and gw.executed == []


async def test_confirmed_proposal_is_executed_for_this_customer(setup):
    tools, gw, _, _ = setup
    await verified(tools)
    tools.register_proposal(REF)
    out = await tools.confirm_action("PR-AAAA1111", True)
    assert out == {
        "status": "done",
        "type": "cancellation",
        "order_id": "SE-100005",
        "order_status": "cancelled",
    }
    assert gw.executed == [("C001", "PR-AAAA1111", "SE-100005")]
    assert tools.state.active_order_id == "SE-100005" and tools.state.open_proposals == {}


async def test_shop_refusal_and_transport_failure(setup):
    tools, gw, _, _ = setup
    await verified(tools)
    tools.register_proposal(REF)
    gw.fail_execute = ShopToolError("already_shipped", "too late")
    assert await tools.confirm_action("PR-AAAA1111", True) == {
        "status": "failed",
        "reason": "already_shipped",
    }
    tools.register_proposal(REF)
    gw.fail_execute = ConnectionError("reset")
    assert await tools.confirm_action("PR-AAAA1111", True) == {"status": "technical_problem"}
    assert "PR-AAAA1111" in tools.state.open_proposals  # outcome unknown: the customer can retry


# --- handoff -------------------------------------------------------------------------------------


async def test_transfer_to_human(setup):
    tools, gw, _, _ = setup
    assert (await tools.transfer_to_human("because"))["status"] == "invalid_reason"
    await verified(tools)
    tools.state.goal = "refund for a double charge"
    out = await tools.transfer_to_human("payment_dispute")
    assert out["status"] == "ticket_created" and out["ticket_id"] == "TK-1"
    customer, reason, summary = gw.tickets[0]
    assert (customer, reason) == ("C001", "payment_dispute") and "double charge" in summary


# --- end to end through both MCP servers ---------------------------------------------------------


async def test_end_to_end_with_the_real_mcp_servers(apps, tokens, tmp_path):
    shop = apps["shop"]
    gateway = ShopGateway(
        "http://mcp-readonly:8000/mcp",
        "http://mcp-readwrite:8000/mcp",
        tokens,
        connect=lambda url, token: connected(
            apps["ro" if "readonly" in url else "rw"], token, url.split("/")[2].split(":")[0]
        ),
    )
    store = CallStore(gateway.record_call)
    state = await store.start("call-e2e")
    tools = CallTools(state, store, gateway, LIMITS)

    phone = shop.conn.execute("SELECT phone FROM customers WHERE id = 'C003'").fetchone()[0]
    assert (await tools.verify_customer(phone))["first_name"] == "Salma"
    assert (await tools.confirm_identity(True))["status"] == "verified"

    # what the brain's Orders specialist would do with a read-only token (Phase 3)
    order = shop.conn.execute(
        "SELECT id FROM orders WHERE customer_id = 'C003' AND status = 'pending'"
    ).fetchone()[0]
    proposal = shop.propose_cancellation(Caller("call-e2e", "C003"), order)
    tools.register_proposal(
        ProposalRef(proposal_id=proposal["proposal_id"], type="cancellation", order_id=order)
    )

    out = await tools.confirm_action(proposal["proposal_id"], True)
    assert out["status"] == "done" and out["order_status"] == "cancelled"
    assert shop.conn.execute("SELECT status FROM orders WHERE id = ?", (order,)).fetchone()[0] == "cancelled"

    ticket = await tools.transfer_to_human("asks_for_human")
    assert (
        shop.conn.execute("SELECT customer_id FROM tickets WHERE id = ?", (ticket["ticket_id"],)).fetchone()[
            0
        ]
        == "C003"
    )
    await store.end("call-e2e", "resolved")
    call = shop.conn.execute(
        "SELECT customer_id, outcome, ended_at FROM calls WHERE id = 'call-e2e'"
    ).fetchone()
    assert call["customer_id"] == "C003" and call["outcome"] == "handoff" and call["ended_at"]
