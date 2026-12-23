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


# The demo shop stores Latin first names. Compare explicit declarations with the
# corresponding Arabic spelling, without fuzzy matching or exposing a surname.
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
_AFFIRMATIVE = re.compile(
    r"^(?:yes|yeah|yep|correct|that['’]s right|that['’]s me|speaking|oui|exactement|c['’]est moi|"
    r"iyeh|iyah|ah|آه|اه|أه|إيه|ايه|إييه|ایە|واه|نعم)\b"
)
_DECLARATION = re.compile(
    r"^(?:i am|i['’]m|this is|je suis|c['’]est|ana|أنا|انا|معايا|معاك)\b[ ,،]*(?:(?:هو|هي|bien)\b[ ,،]*)?"
)
# "c'est moi", "this is he": the declaration names the caller, not another person.
_MYSELF = re.compile(r"^(?:(?:moi|lui|elle)[- ]même|moi|me|he|she|him|her)\b")
_DARIJA_IDENTITY_YES = r"[أإا](?:يوا|ي{1,2}ه)"
_DARIJA_IDENTITY_LEAD_IN = re.compile(rf"^{_DARIJA_IDENTITY_YES}[ ,،]+")
_SARA_VOCATIVE = re.compile(r"^سارة[ ,،]+")
_DARIJA_SPEAKING = re.compile(rf"^{_DARIJA_IDENTITY_YES}[ ،,]+(?:معاك|معايا)(?=[.,،!]|$)")
_DARIJA_PRESENCE = re.compile(r"^(?:أنا|انا) هنا(?=[.,،!]|$)")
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


def only_affirms_identity(reply: str, first_name: str | None) -> bool:
    """The reply is a yes to the name question and nothing else ("Yes, I'm Karim"), so a saved request still
    stands as it was."""
    if not identity_affirmed(reply, first_name):
        return False
    rest = re.sub(r"[ـً-ٰٟ]", "", reply.casefold()).strip(" .!،,")
    rest = _AFFIRMATIVE.sub("", rest).lstrip(" .!،,")
    rest = _MYSELF.sub("", _DECLARATION.sub("", rest))
    for name in _name_variants(first_name):
        rest = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", "", rest)
    return not re.search(r"\w", rest)


def identity_affirmed(reply: str, first_name: str | None, *, require_name: bool = False) -> bool:
    """Live must also interpret the reply as yes. A contradictory self-identification wins."""
    words = re.sub(r"[ـً-ٰٟ]", "", reply.casefold()).strip(" .!،,")
    if not first_name or re.search(
        r"\b(?:not me|not mine|i['’]m not|i am not|pas moi|ماشي أنا|ماشي انا|machi ana)\b", words
    ):
        return False
    yes = _AFFIRMATIVE.match(words)
    speaking = _DARIJA_SPEAKING.match(words)
    rest = words[yes.end() :].lstrip(" .!،,") if yes else _DARIJA_IDENTITY_LEAD_IN.sub("", words)
    if speaking:
        rest = words[speaking.end() :].lstrip(" .!،,")
        presence = _DARIJA_PRESENCE.match(rest)
        if presence:
            rest = rest[presence.end() :].lstrip(" .!،,")
        if not rest or (presence and not _DECLARATION.match(rest)):
            return not require_name
    elif yes or rest != words:
        rest = _SARA_VOCATIVE.sub("", rest)
    declaration = _DECLARATION.match(rest)
    if not declaration:
        return not require_name and bool(yes and not speaking)
    stated = rest[declaration.end() :]
    if myself := _MYSELF.match(stated):
        after = stated[myself.end() :]
        if not after or re.match(r"\s*[.!?]", after):  # the same as a plain "yes", then a new sentence
            return identity_affirmed("yes" + after, first_name, require_name=require_name)
        stated = after.lstrip(" ,،")  # "c'est moi, Hicham" needs the right name
    if not stated:
        return not require_name and (bool(yes) or rest in {"أنا هو", "أنا هي", "انا هو", "انا هي"})
    return any(re.match(re.escape(name) + r"\b", stated) for name in _name_variants(first_name))
