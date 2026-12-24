"""Identity state machine (decision 0003). Pure: the caller does the customer lookup.

anonymous --phone found--> awaiting_confirmation --customer says yes--> verified
     ^                              |
     +---- unknown phone / "no" ----+   each counts as a failure; the 3rd → failed (handoff ticket)
So does another number given instead of an answer, and an unclear reply (the question stays open).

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
    candidate_phone: str | None = None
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
    phone = normalize_phone(raw_phone)
    if phone is None:
        return s, {"status": "invalid_phone"}  # likely a transcription slip: ask again, no penalty
    if s.status == "awaiting_confirmation" and phone != s.candidate_phone:
        # Another number instead of an answer: a name was read out for nothing, so it uses up a try.
        s, out = _fail(s, max_failures, "not_confirmed")
        if s.status == "failed":
            return s, out
    if found is None:
        return _fail(s, max_failures, "not_found")
    customer_id, first_name = found
    nxt = Identity(
        status="awaiting_confirmation",
        candidate_id=customer_id,
        candidate_first_name=first_name,
        candidate_phone=phone,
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


def on_unclear(s: Identity, max_failures: int = DEFAULT_MAX_FAILURES) -> tuple[Identity, dict]:
    """The reply answered nothing: the name question stays open, and it uses up one try."""
    failed, out = _fail(s, max_failures, "wait_for_answer")
    if failed.status == "failed":
        return failed, out
    return s.model_copy(update={"failures": failed.failures}), {"status": "wait_for_answer"}


# The demo shop stores Latin first names; Sara says them in Arabic in a Darija call.
_ARABIC_NAMES = {
    "yasmine": "ياسمين",
    "karim": "كريم",
    "salma": "سلمى",
    "omar": "عمر",
    "imane": "إيمان",
    "youssef": "يوسف",
    "nadia": "نادية",
    "mehdi": "مهدي",
    "hajar": "هاجر",
    "anas": "أنس",
    "khadija": "خديجة",
    "reda": "رضا",
    "fatima zahra": "فاطمة الزهراء",
    "hamza": "حمزة",
    "meryem": "مريم",
    "ayoub": "أيوب",
    "sara": "سارة",
    "othmane": "عثمان",
    "ghita": "غيثة",
    "ilyas": "إلياس",
    "zineb": "زينب",
    "amine": "أمين",
    "houda": "هدى",
    "soufiane": "سفيان",
    "nisrine": "نسرين",
    "adil": "عادل",
    "loubna": "لبنى",
    "hicham": "هشام",
    "asmae": "أسماء",
    "badr": "بدر",
}
_DARIJA_NAME_ALIASES = {"imane": ("إيمانة", "ايمانة")}


def arabic_first_name(first_name: str) -> str | None:
    return _ARABIC_NAMES.get(first_name.casefold())


def _name_variants(first_name: str) -> list[str]:
    name = first_name.casefold()
    variants = [name]
    if arabic := arabic_first_name(first_name):
        variants.extend([arabic, arabic.replace("إ", "ا").replace("أ", "ا")])
    variants.extend(_DARIJA_NAME_ALIASES.get(name, ()))
    return variants


def is_identity_question(text: str, first_name: str | None) -> bool:
    if not first_name:
        return False
    words = re.sub(r"[ـً-ٰٟ]", "", text.casefold())
    for sentence in re.split(r"(?<=[.!?؟])\s+", words):
        for name in _name_variants(first_name):
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", sentence) and (
                sentence.rstrip().endswith(("?", "؟"))
                or re.search(r"\b(?:are you|speaking (?:with|to)|c.est bien|êtes-vous|واش|wach)\b", sentence)
            ):
                return True
    return False
