"""Business rules (ARCHITECTURE §1): every branch, no DB, no LLM."""

from datetime import date, timedelta

import pytest

from shopeasy.shop import rules

TODAY = date(2026, 12, 1)


# --- cancellation ---------------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["pending", "confirmed", "packed"])
def test_cod_order_before_shipping_cancels_without_refund(status):
    d = rules.cancellation(status=status, payment_method="cod", payment_status="unpaid")
    assert (d.allowed, d.code, d.refund_needed) == (True, "ok", False)


def test_paid_card_order_before_shipping_cancels_with_refund_to_approve():
    d = rules.cancellation(status="confirmed", payment_method="card", payment_status="paid")
    assert (d.allowed, d.refund_needed) == (True, True)


@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("shipped", "already_shipped"),
        ("out_for_delivery", "already_shipped"),
        ("delivered", "delivered_use_return"),
        ("cancelled", "already_cancelled"),
    ],
)
def test_cancellation_refused_after_shipping(status, code):
    d = rules.cancellation(status=status, payment_method="card", payment_status="paid")
    assert (d.allowed, d.code, d.refund_needed) == (False, code, False)


# --- returns --------------------------------------------------------------------------------------


def ret(**overrides):
    args = dict(
        category="electronics",
        return_rule="standard",
        order_status="delivered",
        delivered_on=TODAY - timedelta(days=3),
        today=TODAY,
        reason="changed_mind",
        opened=False,
        unused_with_packaging=True,
    )
    return rules.return_eligibility(**(args | overrides))


def test_standard_return_inside_7_days_costs_pickup_fee():
    d = ret()
    assert (d.allowed, d.code, d.window_days, d.pickup_fee_dh) == (True, "ok", 7, 20)
    assert d.deadline == TODAY + timedelta(days=4)


def test_last_day_of_window_is_allowed_and_day_after_is_not():
    assert ret(delivered_on=TODAY - timedelta(days=7)).allowed
    d = ret(delivered_on=TODAY - timedelta(days=8))
    assert (d.allowed, d.code) == (False, "window_passed")


@pytest.mark.parametrize("category", ["fashion", "shoes"])
def test_fashion_and_shoes_get_14_days(category):
    d = ret(category=category, delivered_on=TODAY - timedelta(days=14))
    assert (d.allowed, d.window_days) == (True, 14)
    assert not ret(category=category, delivered_on=TODAY - timedelta(days=15)).allowed


def test_not_delivered_cannot_be_returned():
    d = ret(order_status="shipped", delivered_on=None)
    assert (d.allowed, d.code) == (False, "not_delivered")


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"return_rule": "digital", "category": "digital"}, "non_returnable_digital"),
        ({"return_rule": "underwear", "category": "fashion"}, "non_returnable_underwear"),
        ({"return_rule": "hygiene", "category": "beauty", "opened": True}, "non_returnable_opened_hygiene"),
        ({"unused_with_packaging": False}, "not_unused"),
    ],
)
def test_non_returnable_cases(overrides, code):
    d = ret(**overrides)
    assert (d.allowed, d.code) == (False, code)


def test_unopened_hygiene_item_is_returnable():
    assert ret(return_rule="hygiene", category="beauty", opened=False).allowed


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"return_rule": "digital", "category": "digital"},
        {"return_rule": "underwear", "category": "fashion"},
        {"return_rule": "hygiene", "category": "beauty", "opened": True},
        {"unused_with_packaging": False},
        {"delivered_on": TODAY - timedelta(days=30)},
    ],
)
def test_defective_items_are_always_returnable_within_30_days_for_free(overrides):
    d = ret(reason="defective", **overrides)
    assert (d.allowed, d.code, d.window_days, d.pickup_fee_dh) == (True, "ok", 30, 0)


def test_defective_after_30_days_is_refused():
    d = ret(reason="defective", delivered_on=TODAY - timedelta(days=31))
    assert (d.allowed, d.code) == (False, "defective_window_passed")


def test_unknown_reason_is_rejected():
    with pytest.raises(ValueError):
        ret(reason="because")


# --- refunds --------------------------------------------------------------------------------------


def test_refund_method_options():
    assert rules.refund_methods("card") == ("card",)
    assert rules.refund_methods("cod") == ("store_credit", "bank_transfer")


def test_return_refund_amount_deducts_pickup_fee():
    assert rules.return_refund_amount(unit_price_dh=300, qty=2, pickup_fee_dh=20) == 580
    assert rules.return_refund_amount(unit_price_dh=15, qty=1, pickup_fee_dh=20) == 0


def refund(**overrides):
    args = dict(
        amount_dh=200,
        method="card",
        payment_method="card",
        payment_status="paid",
        order_total_dh=500,
        already_refunded_dh=0,
        iban=None,
    )
    return rules.check_refund(**(args | overrides))


def test_valid_card_refund():
    assert refund().code == "ok"


def test_refund_up_to_remaining_amount():
    assert refund(amount_dh=300, already_refunded_dh=200).allowed
    d = refund(amount_dh=301, already_refunded_dh=200)
    assert (d.allowed, d.code) == (False, "amount_exceeds_refundable")


@pytest.mark.parametrize("amount", [0, -5])
def test_refund_amount_must_be_positive(amount):
    assert refund(amount_dh=amount).code == "amount_exceeds_refundable"


def test_refund_method_must_match_payment():
    assert refund(method="store_credit").code == "method_not_allowed"
    assert refund(method="card", payment_method="cod").code == "method_not_allowed"


def test_unpaid_order_cannot_be_refunded():
    assert refund(payment_method="cod", payment_status="unpaid", method="store_credit").code == "not_paid"


VALID_IBAN = "MA64011519000001205000534921"


def test_bank_transfer_needs_a_valid_iban_or_rib():
    cod = dict(method="bank_transfer", payment_method="cod")
    assert refund(**cod, iban=VALID_IBAN).allowed
    assert refund(**cod, iban="MA64 0115 1900 0001 2050 0053 4921").allowed
    assert refund(**cod, iban="011519000001205000534921").allowed  # 24-digit RIB
    assert refund(**cod, iban=None).code == "invalid_iban"
    assert refund(**cod, iban="MA65011519000001205000534921").code == "invalid_iban"  # bad checksum
    assert refund(**cod, iban="12345").code == "invalid_iban"


def test_store_credit_needs_no_iban():
    assert refund(method="store_credit", payment_method="cod").allowed


# --- handoff reasons ------------------------------------------------------------------------------


def test_nine_handoff_reason_codes():
    assert len(rules.HANDOFF_REASONS) == 9
