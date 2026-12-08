"""ShopEasy business rules (ARCHITECTURE §1): pure functions, the single source of truth.

The MCP servers call these before creating a proposal and again before executing it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

CANCELLABLE_STATUSES = ("pending", "confirmed", "packed")
RETURN_REASONS = ("defective", "changed_mind", "wrong_size", "other")
ReturnReason = Literal["defective", "changed_mind", "wrong_size", "other"]
RefundMethod = Literal["card", "store_credit", "bank_transfer"]
HANDOFF_REASONS = (
    "asks_for_human",
    "identity_failed",
    "out_of_scope",
    "policy_exception",
    "payment_dispute",
    "delivery_problem",
    "escalation",
    "safety_or_fraud",
    "technical_failure",
    "call_time_limit",
)
HandoffReason = Literal[
    "asks_for_human",
    "identity_failed",
    "out_of_scope",
    "policy_exception",
    "payment_dispute",
    "delivery_problem",
    "escalation",
    "safety_or_fraud",
    "technical_failure",
    "call_time_limit",
]

LONG_WINDOW_CATEGORIES = ("fashion", "shoes")
STANDARD_WINDOW_DAYS = 7
LONG_WINDOW_DAYS = 14
DEFECTIVE_WINDOW_DAYS = 30
PICKUP_FEE_DH = 20


@dataclass(frozen=True)
class CancelDecision:
    allowed: bool
    code: str  # ok · already_shipped · delivered_use_return · already_cancelled
    refund_needed: bool = False


@dataclass(frozen=True)
class ReturnDecision:
    allowed: bool
    code: str  # ok · not_delivered · window_passed · defective_window_passed · non_returnable_* · not_unused
    window_days: int | None = None
    deadline: date | None = None
    pickup_fee_dh: int | None = None


@dataclass(frozen=True)
class RefundDecision:
    allowed: bool
    code: str  # ok · not_paid · method_not_allowed · amount_exceeds_refundable · invalid_iban


def cancellation(*, status: str, payment_method: str, payment_status: str) -> CancelDecision:
    if status in CANCELLABLE_STATUSES:
        return CancelDecision(True, "ok", refund_needed=payment_method == "card" and payment_status == "paid")
    if status in ("shipped", "out_for_delivery"):
        return CancelDecision(False, "already_shipped")
    if status == "delivered":
        return CancelDecision(False, "delivered_use_return")
    return CancelDecision(False, "already_cancelled")


def delivery_late(*, order_status: str, eta: str | None, today: date) -> bool:
    """On its way and the promised day has passed: the customer should be offered a ticket."""
    return (
        order_status in ("shipped", "out_for_delivery")
        and eta is not None
        and date.fromisoformat(eta) < today
    )


def return_eligibility(
    *,
    category: str,
    return_rule: str,
    order_status: str,
    delivered_on: date | None,
    today: date,
    reason: str,
    opened: bool,
    unused_with_packaging: bool,
) -> ReturnDecision:
    if reason not in RETURN_REASONS:
        raise ValueError(f"Unknown return reason {reason!r}; expected one of {RETURN_REASONS}")
    if order_status != "delivered" or delivered_on is None:
        return ReturnDecision(False, "not_delivered")

    if reason == "defective":  # always returnable within 30 days, whatever the item, free pickup
        deadline = delivered_on + timedelta(days=DEFECTIVE_WINDOW_DAYS)
        if today > deadline:
            return ReturnDecision(False, "defective_window_passed", DEFECTIVE_WINDOW_DAYS, deadline)
        return ReturnDecision(True, "ok", DEFECTIVE_WINDOW_DAYS, deadline, pickup_fee_dh=0)

    if return_rule == "digital":
        return ReturnDecision(False, "non_returnable_digital")
    if return_rule == "underwear":
        return ReturnDecision(False, "non_returnable_underwear")
    if return_rule == "hygiene" and opened:
        return ReturnDecision(False, "non_returnable_opened_hygiene")
    if not unused_with_packaging:
        return ReturnDecision(False, "not_unused")

    window = LONG_WINDOW_DAYS if category in LONG_WINDOW_CATEGORIES else STANDARD_WINDOW_DAYS
    deadline = delivered_on + timedelta(days=window)
    if today > deadline:
        return ReturnDecision(False, "window_passed", window, deadline)
    return ReturnDecision(True, "ok", window, deadline, pickup_fee_dh=PICKUP_FEE_DH)


def refund_methods(payment_method: str) -> tuple[str, ...]:
    return ("card",) if payment_method == "card" else ("store_credit", "bank_transfer")


def return_refund_amount(*, unit_price_dh: int, qty: int, pickup_fee_dh: int) -> int:
    # Assumption: the pickup fee is deducted from the refund (the policy only fixes the fee).
    return max(0, unit_price_dh * qty - pickup_fee_dh)


def check_refund(
    *,
    amount_dh: int,
    method: str,
    payment_method: str,
    payment_status: str,
    order_total_dh: int,
    already_refunded_dh: int,
    iban: str | None,
) -> RefundDecision:
    if payment_status != "paid":
        return RefundDecision(False, "not_paid")
    if method not in refund_methods(payment_method):
        return RefundDecision(False, "method_not_allowed")
    if not 0 < amount_dh <= order_total_dh - already_refunded_dh:
        return RefundDecision(False, "amount_exceeds_refundable")
    if method == "bank_transfer" and not valid_iban_or_rib(iban):
        return RefundDecision(False, "invalid_iban")
    return RefundDecision(True, "ok")


def normalize_account(value: str) -> str:
    return re.sub(r"[\s-]", "", value).upper()


def valid_iban_or_rib(value: str | None) -> bool:
    if not value:
        return False
    v = normalize_account(value)
    if re.fullmatch(r"\d{24}", v):
        # shortcut: a bare Moroccan RIB is checked for format only; add the RIB key check if real banks are used.
        return True
    if not re.fullmatch(r"MA\d{26}", v):
        return False
    rearranged = v[4:] + v[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1  # ISO 13616 IBAN checksum
