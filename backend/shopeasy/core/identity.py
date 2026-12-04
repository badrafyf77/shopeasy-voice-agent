"""Identity state machine (decision 0003). Pure: the caller does the customer lookup.

anonymous --phone found--> awaiting_confirmation --customer says yes--> verified
     ^                              |
     +---- unknown phone / "no" ----+   each counts as a failure; the 3rd → failed (handoff ticket)

Sara reads back the first name found for the phone; she never sees other customer data.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

IdentityStatus = Literal["anonymous", "awaiting_confirmation", "verified", "failed"]
DEFAULT_MAX_FAILURES = 3


class Identity(BaseModel, frozen=True):
    status: IdentityStatus = "anonymous"
    candidate_id: str | None = None
    candidate_first_name: str | None = None
    customer_id: str | None = None
    first_name: str | None = None
    failures: int = 0


def normalize_phone(raw: str) -> str | None:
    """Moroccan mobile/landline as 0XXXXXXXXX (accepts +212 / 00212 / 212 prefixes, spaces, dots, dashes)."""
    digits = re.sub(r"\D", "", raw or "")
    for prefix in ("00212", "212"):
        if digits.startswith(prefix):
            digits = "0" + digits[len(prefix) :]
            break
    return digits if re.fullmatch(r"0[5-7]\d{8}", digits) else None


def _fail(s: Identity, max_failures: int, status: str) -> tuple[Identity, dict]:
    failures = s.failures + 1
    if failures >= max_failures:
        return Identity(status="failed", failures=failures), {
            "status": "handoff",
            "reason": "identity_failed",
        }
    return Identity(failures=failures), {"status": status, "attempts_left": max_failures - failures}


def on_phone(
    s: Identity,
    raw_phone: str,
    found: tuple[str, str] | None,
    max_failures: int = DEFAULT_MAX_FAILURES,
) -> tuple[Identity, dict]:
    """`found` = (customer_id, first_name) for the normalized phone, or None."""
    if s.status == "failed":
        return s, {"status": "handoff", "reason": "identity_failed"}
    if s.status == "verified":
        return s, {"status": "already_verified", "first_name": s.first_name}
    if normalize_phone(raw_phone) is None:
        return s, {"status": "invalid_phone"}  # likely a transcription slip: ask again, no penalty
    if found is None:
        return _fail(s, max_failures, "not_found")
    customer_id, first_name = found
    nxt = Identity(
        status="awaiting_confirmation",
        candidate_id=customer_id,
        candidate_first_name=first_name,
        failures=s.failures,
    )
    return nxt, {"status": "confirm_name", "first_name": first_name}


def on_confirmation(
    s: Identity, confirmed: bool, max_failures: int = DEFAULT_MAX_FAILURES
) -> tuple[Identity, dict]:
    if s.status == "failed":
        return s, {"status": "handoff", "reason": "identity_failed"}
    if s.status != "awaiting_confirmation":
        return s, {"status": "no_pending_check"}
    if not confirmed:
        return _fail(s, max_failures, "not_confirmed")
    verified = Identity(
        status="verified", customer_id=s.candidate_id, first_name=s.candidate_first_name, failures=s.failures
    )
    return verified, {"status": "verified", "first_name": verified.first_name}
