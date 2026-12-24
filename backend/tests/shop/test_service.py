"""Shop service (behind the MCP tools): data, refusals and containment. Demo customers: seed.py."""

import json
from datetime import date

import pytest
from shopeasy.shop.db import connect, shift_dates
from shopeasy.shop.search import build_indexes
from shopeasy.shop.service import Caller, Shop, ShopError

VALID_IBAN = "MA64011519000001205000534921"


@pytest.fixture
def shop(shop_db):
    conn = connect(shop_db)
    return Shop(conn, *build_indexes(conn, "fake", None))


def orders_of(shop, cid):
    return [
        r[0] for r in shop.conn.execute("SELECT id FROM orders WHERE customer_id = ? ORDER BY id", (cid,))
    ]


def first_order(shop, cid, status):
    return shop.conn.execute(
        "SELECT id FROM orders WHERE customer_id = ? AND status = ? ORDER BY id", (cid, status)
    ).fetchone()[0]


def caller(cid=None, write=(), call="call-1", scopes=None):
    s = scopes or ({"read", "write"} if write else {"read"})
    return Caller(call, cid, frozenset(s), tuple(write))


def err(fn, *a, **kw):
    with pytest.raises(ShopError) as e:
        fn(*a, **kw)
    return e.value.code


# --- read ------------------------------------------------------------------------------------------


def test_orders_need_a_verified_customer(shop):
    assert err(shop.list_my_orders, caller()) == "identity_not_verified"
    assert err(shop.get_order, caller(), "SE-100001") == "identity_not_verified"


def test_customer_sees_only_their_orders(shop):
    mine = shop.list_my_orders(caller("C001"))
    assert sorted(o["order_id"] for o in mine) == orders_of(shop, "C001")
    for o in mine:  # every item's name, so "the dress" can be matched without the order number
        names = [i["name"] for i in shop.get_order(caller("C001"), o["order_id"])["items"]]
        assert o["items"] == names and names
    other = orders_of(shop, "C002")[0]
    assert err(shop.get_order, caller("C001"), other) == "order_not_found"
    assert err(shop.track_delivery, caller("C001"), other) == "order_not_found"
    assert err(shop.get_return_policy, caller("C001"), other) == "order_not_found"


def test_order_numbers_as_speech_transcribes_them(shop):
    """Live writes "SE100017" (no dash) or "SE 100017"; the brain passed it on and the shop said
    order_not_found in 5 of 6 local voice calls."""
    oid = first_order(shop, "C001", "shipped")
    digits = oid.split("-")[1]
    for spoken in (f"SE{digits}", f"se {digits}", f"SE - {digits}", f"S.E.{digits}"):
        assert shop.get_order(caller("C001"), spoken)["order_id"] == oid, spoken
    assert err(shop.get_order, caller("C001"), digits) == "order_not_found"  # no shop prefix: not guessed


def test_order_details_and_tracking(shop):
    oid = first_order(shop, "C001", "shipped")
    order = shop.get_order(caller("C001"), oid.lower())  # ids are case-insensitive
    assert order["status"] == "shipped" and order["total_dh"] == sum(
        i["qty"] * i["unit_price_dh"] for i in order["items"]
    )
    track = shop.track_delivery(caller("C001"), oid)
    assert track["shipped"] and track["eta"] == "2026-12-03" and track["events"][-1]["status"] == "in_transit"
    assert track["late"] is False and order["delivery"]["late"] is False
    pending = first_order(shop, "C003", "pending")
    assert shop.track_delivery(caller("C003"), pending) == {
        "order_id": pending,
        "order_status": "pending",
        "shipped": False,
        "delivered": False,
    }


@pytest.mark.parametrize(
    ("customer_id", "status", "shipped", "delivered"),
    [
        ("C002", "confirmed", False, False),
        ("C001", "shipped", True, False),
        ("C004", "delivered", True, True),
    ],
)
def test_order_progress_is_available_without_a_carrier_record(shop, customer_id, status, shipped, delivered):
    customer = caller(customer_id)
    order_id = first_order(shop, customer_id, status)
    shop.conn.execute(
        "DELETE FROM tracking_events WHERE delivery_id IN (SELECT id FROM deliveries WHERE order_id = ?)",
        (order_id,),
    )
    shop.conn.execute("DELETE FROM deliveries WHERE order_id = ?", (order_id,))

    order = shop.get_order(customer, order_id)
    tracking = shop.track_delivery(customer, order_id)
    policy = shop.get_return_policy(customer, order_id)

    assert order["delivery"] is None
    for source in (order, tracking, policy):
        assert source["shipped"] is shipped
        assert source["delivered"] is delivered
    assert (policy["items"][0]["if_defective"]["code"] == "not_delivered") is not delivered


def test_a_passed_eta_is_late_and_shifting_the_date_keeps_it_late(shop):
    late = first_order(shop, "C012", "shipped")  # ETA 3 days before the seed's today (demo note #1)
    track = shop.track_delivery(caller("C012"), late)
    assert (
        track["late"] and track["eta"] == "2026-11-28" and track["events"][-1]["happened_on"] == "2026-11-26"
    )
    assert shift_dates(shop.conn, date(2026, 12, 8)) == 7  # the real date, at server start
    track = shop.track_delivery(caller("C012"), late)
    assert (
        track["late"] and track["eta"] == "2026-12-05" and track["events"][-1]["happened_on"] == "2026-12-03"
    )
    assert shift_dates(shop.conn, date(2026, 12, 8)) == 0


def test_shift_keeps_days_ago_and_leaves_call_made_rows(shop):
    def codes():
        item = shop.get_return_policy(caller("C004"), orders_of(shop, "C004")[0])["items"][0]
        return item["if_unused_and_unopened"]["code"], item["if_defective"]["code"]

    before = codes()
    shop.conn.execute("PRAGMA foreign_keys=OFF")  # a fake proposal id
    rid = shop.conn.execute("SELECT id FROM refunds LIMIT 1").fetchone()[0]
    shop.conn.execute(
        "UPDATE refunds SET proposal_id = 'PR-x', created_on = '2026-12-01' WHERE id = ?", (rid,)
    )
    shift_dates(shop.conn, date(2027, 1, 10))
    assert codes() == before  # still delivered 20 days ago
    made = shop.conn.execute("SELECT created_on FROM refunds WHERE id = ?", (rid,)).fetchone()[0]
    assert made == "2026-12-01"  # made during a call: the real day it happened


def test_return_policy_per_item_uses_the_rules(shop):
    tv = orders_of(shop, "C004")[0]  # delivered 20 days ago
    item = shop.get_return_policy(caller("C004"), tv)["items"][0]
    assert item["if_unused_and_unopened"]["code"] == "window_passed"
    assert item["if_defective"] == {
        "allowed": True,
        "code": "ok",
        "deadline": "2026-12-11",
        "pickup_fee_dh": 0,
        "refund_after_inspection_dh": 3290,
    }
    assert "7 days" in shop.get_return_policy(caller())["policy"]  # general policy needs no identity
    assert "7 jours" in shop.get_return_policy(caller(), language="fr")["policy"]


def test_product_search_filters_in_sql_and_ranks_semantically(shop):
    hits = shop.search_products("smartphone", category="electronics", max_price_dh=3000)
    assert hits[0]["name"] == "Redmi Note 14 smartphone"
    assert all(h["category"] == "electronics" and h["price_dh"] <= 3000 for h in hits)
    assert all(h["in_stock"] for h in shop.search_products("shoes", in_stock=True, limit=20))
    assert err(shop.get_product, "P999") == "product_not_found"
    assert shop.get_product("P001")["returnable"] is True


def test_faq_search_answers_in_the_requested_language(shop):
    assert shop.search_faq("can I pay cash when it arrives")[0]["faq_id"] == "FAQ04"
    assert shop.search_faq("livraison gratuite ?", language="fr")[0]["answer"].startswith(
        "La livraison est gratuite"
    )


# --- proposals and execution ---------------------------------------------------------------------


def test_cod_cancellation_full_flow_and_guards(shop):
    oid = first_order(shop, "C003", "pending")
    p = shop.propose_cancellation(caller("C003"), oid)
    assert p["status"] == "awaiting_confirmation" and p["refund_needed"] is False
    assert shop.conn.execute("SELECT status FROM orders WHERE id = ?", (oid,)).fetchone()[0] == "pending"

    assert err(shop.execute_proposal, caller("C003", write=[oid]), p["proposal_id"], False) == "not_confirmed"
    assert err(shop.execute_proposal, caller("C003"), p["proposal_id"], True) == "second_factor_required"
    other_order = orders_of(shop, "C003")[1]
    assert err(shop.execute_proposal, caller("C003", write=[other_order]), p["proposal_id"], True) == (
        "second_factor_required"
    )
    assert err(shop.execute_proposal, caller("C003", write=[oid], call="call-2"), p["proposal_id"], True) == (
        "proposal_not_found"
    )
    assert (
        err(shop.execute_proposal, caller("C001", write=[oid]), p["proposal_id"], True)
        == "proposal_not_found"
    )

    done = shop.execute_proposal(caller("C003", write=[oid]), p["proposal_id"], True)
    assert done["order_status"] == "cancelled"
    assert shop.conn.execute("SELECT status FROM orders WHERE id = ?", (oid,)).fetchone()[0] == "cancelled"
    # a retry after a lost answer reports the same result, and does nothing twice
    assert shop.execute_proposal(caller("C003", write=[oid]), p["proposal_id"], True) == done
    audited = "SELECT COUNT(*) FROM audit_log WHERE action = 'execute_cancellation' AND target = ?"
    assert shop.conn.execute(audited, (p["proposal_id"],)).fetchone()[0] == 1


def test_card_cancellation_creates_a_refund_waiting_for_human_approval(shop):
    oid = first_order(shop, "C002", "confirmed")
    p = shop.propose_cancellation(caller("C002"), oid)
    assert p["refund_needed"] and p["refund_amount_dh"] == 8990 and p["refund_needs_human_approval"]
    done = shop.execute_proposal(caller("C002", write=[oid]), p["proposal_id"], True)
    refund = shop.conn.execute(
        "SELECT * FROM refunds WHERE id = ?", (done["refund"]["refund_id"],)
    ).fetchone()
    assert (refund["amount_dh"], refund["method"], refund["status"]) == (8990, "card", "pending_approval")


def test_shipped_order_cannot_be_cancelled(shop):
    assert (
        err(shop.propose_cancellation, caller("C001"), first_order(shop, "C001", "shipped"))
        == "already_shipped"
    )


def test_rules_are_rechecked_at_execution(shop):
    oid = first_order(shop, "C009", "packed")
    p = shop.propose_cancellation(caller("C009"), oid)
    shop.conn.execute(
        "UPDATE orders SET status = 'shipped' WHERE id = ?", (oid,)
    )  # courier took it meanwhile
    assert (
        err(shop.execute_proposal, caller("C009", write=[oid]), p["proposal_id"], True) == "already_shipped"
    )
    assert shop.get_proposal(caller("C009"), p["proposal_id"])["status"] == "failed"


def test_cod_return_needs_a_refund_method_then_schedules_pickup(shop):
    oid = first_order(shop, "C001", "delivered")
    item = shop.get_order(caller("C001"), oid)["items"][0]  # earbuds, 899 DH, delivered 3 days ago
    args = dict(
        order_id=oid,
        order_item_id=item["order_item_id"],
        reason="changed_mind",
        unused_with_packaging=True,
        opened=False,
    )
    assert err(shop.propose_return, caller("C001"), **args) == "refund_method_needed"
    assert err(shop.propose_return, caller("C001"), **args, refund_method="card") == "refund_method_needed"
    assert (
        err(shop.propose_return, caller("C001"), **args, refund_method="bank_transfer", iban="123")
        == "invalid_iban"
    )

    p = shop.propose_return(caller("C001"), **args, refund_method="bank_transfer", iban=VALID_IBAN)
    assert (p["pickup_fee_dh"], p["refund_after_inspection_dh"], p["account"]) == (20, 879, "•••• 4921")
    assert "iban" not in p  # the full account number never goes back to the model
    done = shop.execute_proposal(caller("C001", write=[oid]), p["proposal_id"], True)
    assert done["return_status"] == "pickup_scheduled"
    assert err(shop.propose_return, caller("C001"), **args, refund_method="store_credit") == "return_exists"


def test_non_returnable_items_except_when_defective(shop):
    oid = orders_of(shop, "C005")[0]  # jeans + underwear, delivered 10 days ago
    underwear = next(i for i in shop.get_order(caller("C005"), oid)["items"] if "boxer" in i["name"])
    args = dict(
        order_id=oid, order_item_id=underwear["order_item_id"], unused_with_packaging=True, opened=False
    )
    assert (
        err(shop.propose_return, caller("C005"), reason="changed_mind", **args) == "non_returnable_underwear"
    )
    p = shop.propose_return(caller("C005"), reason="defective", refund_method="store_credit", **args)
    assert p["pickup_fee_dh"] == 0 and p["refund_after_inspection_dh"] == 179
    assert err(shop.propose_return, caller("C005"), reason="because", **args) == "invalid_reason"


def test_refund_proposals_are_checked_against_the_order(shop):
    pending_cod = first_order(shop, "C003", "pending")
    assert err(shop.propose_refund, caller("C003"), pending_cod, "store_credit", "test") == "not_paid"
    tv = orders_of(shop, "C004")[0]
    assert (
        err(shop.propose_refund, caller("C004"), tv, "card", "test", amount_dh=99999)
        == "amount_exceeds_refundable"
    )
    assert err(shop.propose_refund, caller("C004"), tv, "store_credit", "test") == "method_not_allowed"
    assert err(shop.propose_refund, caller("C004"), tv, "card", "test", amount_dh=0) == (
        "amount_exceeds_refundable"
    )
    p = shop.propose_refund(caller("C004"), tv, "card", "screen arrived cracked", amount_dh=500)
    done = shop.execute_proposal(caller("C004", write=[tv]), p["proposal_id"], True)
    assert done["refund_status"] == "pending_approval"
    # the pending refund counts: only 3290 - 500 is left
    assert (
        err(shop.propose_refund, caller("C004"), tv, "card", "again", amount_dh=2791)
        == "amount_exceeds_refundable"
    )


# --- tickets, notifications, audit ----------------------------------------------------------------


def test_tickets_work_for_unverified_callers_with_a_valid_reason(shop):
    t = shop.create_ticket(caller(), "identity_failed", "Caller could not confirm identity 3 times.")
    assert t["ticket_id"].startswith("TK-") and "24 hours" in t["callback"]
    assert err(shop.create_ticket, caller(), "because", "x") == "invalid_reason_code"


def test_ticket_summary_is_system_only_and_for_the_tokens_own_call(shop):
    t = shop.create_ticket(caller("C001"), "asks_for_human", "template")
    system = caller(scopes={"system"})
    assert err(shop.set_ticket_summary, caller("C001"), t["ticket_id"], "EN: x") == "forbidden"
    assert err(shop.set_ticket_summary, caller(scopes={"system"}, call="call-2"), t["ticket_id"], "x") == (
        "ticket_not_found"
    )
    shop.set_ticket_summary(system, t["ticket_id"], "EN: wants a person\nFR: veut une personne")
    row = shop.conn.execute("SELECT summary FROM tickets WHERE id = ?", (t["ticket_id"],)).fetchone()
    assert row[0].startswith("EN: wants a person")
    assert err(shop.create_ticket, caller("C001"), "asks_for_human", "  ") == "empty_summary"


def test_notifications_are_system_only(shop):
    assert err(shop.add_notification, caller("C001"), "C001", "Hi", "x") == "forbidden"
    sys = caller(call="workflow", scopes={"read", "system"})
    assert shop.add_notification(sys, "C001", "Refund approved", "Your refund was approved.")[
        "notification_id"
    ]
    assert err(shop.add_notification, sys, "C999", "Hi", "x") == "customer_not_found"


def test_every_write_is_audited(shop):
    oid = first_order(shop, "C003", "pending")
    p = shop.propose_cancellation(caller("C003"), oid)
    shop.execute_proposal(caller("C003", write=[oid]), p["proposal_id"], True)
    shop.create_ticket(caller(), "asks_for_human", "Wants a person.")
    rows = shop.conn.execute("SELECT actor, action, target, details FROM audit_log ORDER BY id").fetchall()
    assert [(r["actor"], r["action"]) for r in rows] == [
        ("C003", "propose_cancellation"),
        ("C003", "execute_cancellation"),
        ("anonymous", "create_ticket"),
    ]
    assert json.loads(rows[1]["details"])["order_status"] == "cancelled"


def test_demo_and_manager_reads_are_system_only(shop):
    sys = caller(call="manager", scopes={"read", "system"})
    for read in (shop.demo_customers, shop.list_tickets):
        assert err(read, caller("C001")) == "forbidden"
    assert err(shop.list_notifications, caller("C001"), "C001") == "forbidden"

    demo = shop.demo_customers(sys)
    assert demo[0]["customer_id"] == "C001" and demo[0]["orders"] and demo[0]["situations"]

    shop.create_ticket(caller("C002"), "payment_dispute", "charged twice")
    [t] = shop.list_tickets(sys)
    assert (t["reason_code"], t["customer_id"], t["status"]) == ("payment_dispute", "C002", "open")
    assert shop.list_tickets(sys, status="closed") == []

    assert err(shop.close_ticket, caller("C002"), t["ticket_id"]) == "forbidden"
    assert err(shop.close_ticket, sys, "TK-NONE") == "ticket_not_found"
    for _ in range(2):  # a second click changes nothing
        shop.close_ticket(sys, t["ticket_id"])
    assert shop.list_tickets(sys) == [] and len(shop.list_tickets(sys, status="closed")) == 1
    audited = "SELECT COUNT(*) FROM audit_log WHERE action = 'close_ticket' AND target = ?"
    assert shop.conn.execute(audited, (t["ticket_id"],)).fetchone()[0] == 1

    shop.add_notification(sys, "C001", "Refund approved", "Your refund was approved.")
    shop.add_notification(sys, "C001", "Refund paid", "Paid to your card.")
    inbox = shop.list_notifications(sys, "C001")
    assert [n["title"] for n in inbox] == ["Refund paid", "Refund approved"]  # newest first
    assert shop.list_notifications(sys, "C002") == []
