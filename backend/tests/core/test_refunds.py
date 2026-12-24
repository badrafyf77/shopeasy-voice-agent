"""Durable refund workflow through both MCP servers, with a real SQLite checkpointer. Free."""

import pytest
from shopeasy.core.refunds import RefundNotWaiting, open_refund_workflow
from shopeasy.shop.service import Caller

from tests.mcp_harness import harness_gateway, raw_status


def confirmed_refund(shop, customer="C004", amount=100):
    order = shop.conn.execute(
        "SELECT id FROM orders WHERE customer_id = ? AND payment_method = 'card' AND payment_status = 'paid'",
        (customer,),
    ).fetchone()[0]
    p = shop.propose_refund(Caller("call-r", customer), order, "card", "late delivery", amount, None)
    writer = Caller("call-r", customer, frozenset({"read", "write"}), (order,))
    return shop.execute_proposal(writer, p["proposal_id"], True)["refund_id"], order


def refund_row(shop, refund_id):
    return shop.conn.execute("SELECT status, decided_by FROM refunds WHERE id = ?", (refund_id,)).fetchone()


def inbox(shop, customer):
    return shop.conn.execute(
        "SELECT title, body FROM notifications WHERE customer_id = ? ORDER BY id DESC", (customer,)
    ).fetchall()


async def test_refund_waits_for_the_manager_across_a_restart_then_pays_and_notifies(apps, tokens, tmp_path):
    shop, gateway, path = apps["shop"], harness_gateway(apps, tokens), tmp_path / "wf.db"
    refund_id, order = confirmed_refund(shop)

    async with open_refund_workflow(gateway, path) as wf:
        await wf.start(refund_id)
        assert await wf.waiting(refund_id)
    assert [r["refund_id"] for r in await gateway.list_refunds()].count(refund_id) == 1
    assert refund_row(shop, refund_id)["status"] == "pending_approval"

    async with open_refund_workflow(gateway, path) as wf:  # the backend restarted
        assert await wf.waiting(refund_id)
        refund = await wf.decide(refund_id, True, "manager")
        assert refund["status"] == "paid" and not await wf.waiting(refund_id)
        with pytest.raises(RefundNotWaiting):
            await wf.decide(refund_id, False, "manager")

    assert tuple(refund_row(shop, refund_id)) == ("paid", "manager")
    title, body = inbox(shop, "C004")[0]
    assert title == "Refund approved" and f"100 DH for order {order}" in body and "to your card" in body
    # what the Returns & Refunds specialist sees on a later call
    seen = shop.get_order(Caller("call-later", "C004"), order)["refunds"]
    assert any(r["refund_id"] == refund_id and r["status"] == "paid" for r in seen)


async def test_rejected_refund_is_not_paid_and_the_customer_is_told(apps, tokens, tmp_path):
    shop, gateway = apps["shop"], harness_gateway(apps, tokens)
    refund_id, _ = confirmed_refund(shop)
    async with open_refund_workflow(gateway, tmp_path / "wf.db") as wf:
        # never started (e.g. created before the workflow existed): decide starts it first
        assert (await wf.decide(refund_id, False, "manager"))["status"] == "rejected"
    assert refund_row(shop, refund_id)["status"] == "rejected"
    assert inbox(shop, "C004")[0]["title"] == "Refund not approved"


@pytest.mark.parametrize("step", ["decide_refund", "pay_refund", "notify"])
@pytest.mark.parametrize("answer_lost", [False, True])
async def test_the_next_click_finishes_a_refund_whose_step_failed(
    apps, tokens, tmp_path, monkeypatch, step, answer_lost
):
    """The payment failed once after the approval: the refund stayed approved, unpaid, and no click could move it."""
    shop, gateway = apps["shop"], harness_gateway(apps, tokens)
    refund_id, _ = confirmed_refund(shop)
    working = getattr(gateway, step)

    async def fails_once(*args):
        monkeypatch.setattr(gateway, step, working)
        if answer_lost:  # the shop did it, but the answer never arrived
            await working(*args)
        raise ConnectionError("shop restarting")

    monkeypatch.setattr(gateway, step, fails_once)
    async with open_refund_workflow(gateway, tmp_path / "wf.db") as wf:
        await wf.start(refund_id)
        with pytest.raises(ConnectionError):
            await wf.decide(refund_id, True, "manager")
        with pytest.raises(
            RefundNotWaiting
        ):  # the decision stands: a later "reject" cannot turn into a payment
            await wf.decide(refund_id, False, "manager")
        assert (await wf.decide(refund_id, True, "manager"))["status"] == "paid"
        with pytest.raises(RefundNotWaiting):
            await wf.decide(refund_id, True, "manager")
    paid = "SELECT COUNT(*) FROM audit_log WHERE action = 'refund_paid' AND target = ?"
    assert shop.conn.execute(paid, (refund_id,)).fetchone()[0] == 1
    assert inbox(shop, "C004")[0]["title"] == "Refund approved"


async def test_refund_tools_are_system_only(apps, tokens):
    from tests.test_mcp_servers import error, rw

    customer = tokens.issue("call-1", "C004")
    assert error(await rw(apps, customer, "list_refunds")) == "forbidden"
    assert (
        error(await rw(apps, customer, "decide_refund", refund_id="RF-1", approve=True, decided_by="me"))
        == "forbidden"
    )
    assert error(await rw(apps, customer, "pay_refund", refund_id="RF-1")) == "forbidden"
    assert await raw_status(apps["rw"], None, "mcp-readwrite") == 401
