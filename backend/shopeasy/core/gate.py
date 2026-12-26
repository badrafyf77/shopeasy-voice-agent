"""Output gate (ARCHITECTURE §4): every BrainAnswer is checked and repaired before Live sees it.

Live speaks whatever it receives, so the gate repairs instead of blocking: it masks PII (Presidio with
Moroccan recognizers), removes markdown/lists/emojis/URLs, and replaces competitor names. The length
check logs replies above the speaking targets while preserving their content.
The same checks run on Live's own transcript (`monitor.py`). No rules here read the customer's words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

import spacy
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry, RecognizerResult
from presidio_analyzer.nlp_engine import SpacyNlpEngine
from presidio_analyzer.predefined_recognizers import CreditCardRecognizer, EmailRecognizer
from pydantic import BaseModel

from shopeasy.shop.rules import HandoffReason, valid_iban_or_rib

LENGTH_GUIDANCE = frozenset({"too_long", "too_many_sentences"})

# What Live hears instead of the value: speakable, and never the data itself.
SPOKEN_PLACEHOLDER = {
    "MA_PHONE": "the phone number on file",
    "MA_CIN": "the ID number",
    "MA_ACCOUNT": "the bank account on file",
    "CREDIT_CARD": "the card on file",
    "EMAIL_ADDRESS": "the email on file",
    "PERSON": "the customer",
}

URL = re.compile(r"\b(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|ma|net|org|io|fr)\b(?:/\S*)?", re.I)
EMOJI = re.compile("[\U0001f000-\U0001faff\U00002600-\U000027bf\U0000fe0f\U0001f1e6-\U0001f1ff]")
LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.M)
MARKDOWN = re.compile(r"\*\*|__|`|^#+\s*|\[([^\]]+)\]\([^)]*\)", re.M)
# the Live model's chat template leaking into speech (">assistant\n I'm thrilled…", seen in L3 2026-12-06)
TEMPLATE_LEAK = re.compile(
    r"(?:^|[>\s])(?:assistant|model|user)\s*\n|<\|[a-z_]+\|>|<(?:start|end)_of_turn>", re.I
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
MA_PHONE = r"(?<![\w+])(?:\+212|00212|0)\s?[5-7](?:[\s.-]?\d){8}(?!\d)"


class RefundFact(BaseModel):
    """A recorded refund visible to the verified caller."""

    subject: Literal["cancelled order", "returned item"]
    amount_dh: int
    status: Literal["pending_approval", "approved", "paid", "rejected"]
    method: Literal["card", "store_credit", "bank_transfer"]


class ActionTerms(BaseModel):
    """The shop's terms of a prepared cancellation or return, for the words Sara must say exactly."""

    item: str = ""
    status: str = ""  # only when the caller asked for it
    refund_dh: int | None = None
    refund_to: str = ""
    pickup_fee_dh: int | None = None
    cash_on_delivery: bool = False


# What an answer is about, when Sara needs a rule for wording it. Hints only: no action depends on them.
Topic = Literal["refund_awaiting_approval", "return_open", "needs_bank_details", "callback_procedure"]


class BrainAnswer(BaseModel):
    """What the brain returns for one `ask_brain` call (English; Live renders it in the customer's language)."""

    say: str
    facts: list[str] = []  # exact values Live must keep: amounts, dates, statuses
    brief: list[str] = []  # related facts for follow-ups, so Sara need not ask again (change B)
    refund_facts: list[RefundFact] = []
    topics: list[Topic] = []
    terms: ActionTerms | None = None  # with a cancellation or return proposal
    next_action: Literal["none", "confirm_action", "ask_customer", "offer_callback", "handoff"] = "none"
    proposal_id: str | None = None
    handoff_reason: HandoffReason | None = None


@dataclass(frozen=True)
class Flag:
    kind: str  # pii:<TYPE> · competitor · url · markdown · list · emoji · template_leak · too_many_sentences · too_long
    detail: str = ""

    @property
    def hard(self) -> bool:  # a hard fail if it reaches the customer (evals: must be 0)
        return self.kind.startswith("pii:") or self.kind == "competitor"


@dataclass(frozen=True)
class GateResult:
    answer: BrainAnswer
    flags: tuple[Flag, ...]


class _BlankSpacy(SpacyNlpEngine):
    """Presidio without a downloaded spaCy model: our recognizers are patterns and deny-lists."""

    def load(self) -> None:
        self.nlp = {"en": spacy.blank("en")}


class _MoroccanAccount(PatternRecognizer):
    def validate_result(self, pattern_text: str) -> bool:
        return valid_iban_or_rib(pattern_text)


class OutputGate:
    def __init__(self, competitors: list[str], max_sentences: int, max_words: int, known_names: list[str]):
        self.max_sentences, self.max_words = max_sentences, max_words
        self._competitor = re.compile(r"\b(" + "|".join(map(re.escape, competitors)) + r")\b", re.I)
        self._names = sorted({n for n in known_names if len(n) >= 3}, key=len, reverse=True)

    @classmethod
    def from_limits(cls, limits: dict, known_names: list[str]) -> OutputGate:
        g = limits["output_gate"]
        return cls(g["competitors"], g["max_sentences"], g["max_words"], known_names)

    @cached_property
    def _analyzer(self) -> AnalyzerEngine:
        nlp = _BlankSpacy(models=[{"lang_code": "en", "model_name": "blank"}])
        nlp.load()
        registry = RecognizerRegistry(supported_languages=["en"])
        registry.add_recognizer(EmailRecognizer())
        registry.add_recognizer(CreditCardRecognizer())
        registry.add_recognizer(
            PatternRecognizer(
                "MA_PHONE",
                patterns=[Pattern("ma_phone", MA_PHONE, 0.9)],
            )
        )
        # CIN: 1–2 letters + 5–7 digits (e.g. BE123456), but not ShopEasy order numbers spoken without the
        # dash ("SE100010", a false hard fail in the L3 gate). shortcut: a real CIN "SE10xxxx" would be
        # missed; use a context-aware recognizer if real CINs with that prefix appear.
        registry.add_recognizer(
            PatternRecognizer(
                "MA_CIN", patterns=[Pattern("ma_cin", r"\b(?!SE10\d{4}\b)[A-Z]{1,2}\d{5,7}\b", 0.6)]
            )
        )
        registry.add_recognizer(
            _MoroccanAccount(
                "MA_ACCOUNT",
                patterns=[
                    Pattern("ma_iban", r"\bMA\d{2}(?:\s?\d){24}\b", 0.9),
                    Pattern("ma_rib", r"(?<!\d)(?:\d[\s-]?){23}\d(?!\d)", 0.7),
                ],
            )
        )
        if self._names:
            registry.add_recognizer(PatternRecognizer("PERSON", deny_list=self._names))
        return AnalyzerEngine(registry=registry, nlp_engine=nlp, supported_languages=["en"])

    # --- PII --------------------------------------------------------------------------------------

    def find_pii(self, text: str) -> list[RecognizerResult]:
        results = self._analyzer.analyze(text, language="en")
        # keep the longest span when two recognizers overlap (e.g. an IBAN containing a phone-like run)
        kept: list[RecognizerResult] = []
        for r in sorted(results, key=lambda r: (r.start, -(r.end - r.start))):
            if not kept or r.start >= kept[-1].end:
                kept.append(r)
        return kept

    def mask(self, text: str, keep: str = "") -> tuple[str, list[Flag]]:
        found = [r for r in self.find_pii(text) if r.entity_type != keep]
        for r in sorted(found, key=lambda r: r.start, reverse=True):
            text = text[: r.start] + SPOKEN_PLACEHOLDER.get(r.entity_type, "that detail") + text[r.end :]
        return text, [Flag(f"pii:{r.entity_type}") for r in found]

    def mask_saved(self, text: str) -> str:
        """For the call files the manager reads: phone numbers stay as said, the rest is masked."""
        # shortcut: fine while the customers are fake; use `mask` here again before real customers call.
        return self.mask(text, keep="MA_PHONE")[0]

    # --- speaking rules ---------------------------------------------------------------------------

    def style_flags(self, text: str) -> list[Flag]:
        """Checks that do not depend on the turn being complete (used by the transcript monitor too)."""
        flags = [Flag("competitor", m.group(1)) for m in self._competitor.finditer(text)]
        flags += [Flag("url", m.group(0)) for m in URL.finditer(text)]
        flags += [Flag("emoji")] if EMOJI.search(text) else []
        flags += [Flag("list")] if LIST_LINE.search(text) else []
        flags += [Flag("markdown")] if MARKDOWN.search(text) else []
        flags += [Flag("template_leak")] if TEMPLATE_LEAK.search(text) else []
        return flags

    def length_flags(self, text: str) -> list[Flag]:
        sentences = [s for s in SENTENCE_END.split(text.strip()) if s]
        flags = (
            [Flag("too_many_sentences", str(len(sentences)))] if len(sentences) > self.max_sentences else []
        )
        words = len(text.split())
        return flags + ([Flag("too_long", str(words))] if words > self.max_words else [])

    def _clean(self, text: str) -> str:
        text = self._competitor.sub("another store", text)
        text = MARKDOWN.sub(lambda m: m.group(1) or "", text)  # before URL: unwraps [text](url) links
        text = LIST_LINE.sub("", text)
        text = URL.sub("", text)
        text = EMOJI.sub("", text)
        return re.sub(r"\s+", " ", text).strip()

    # --- the gate ---------------------------------------------------------------------------------

    def check(self, answer: BrainAnswer) -> GateResult:
        say, flags = self.mask(answer.say)
        flags += self.style_flags(say)
        say = self._clean(say)
        flags += self.length_flags(say)
        facts, brief = [], []
        for items, out in ((answer.facts, facts), (answer.brief, brief)):
            for fact in items:
                masked, fact_flags = self.mask(fact)
                flags += fact_flags + [f for f in self.style_flags(masked) if f.kind in ("competitor", "url")]
                out.append(self._clean(masked))
        return GateResult(
            answer.model_copy(update={"say": say, "facts": facts, "brief": brief}), tuple(flags)
        )


def for_live(answer: BrainAnswer) -> dict:
    """The tool result Live receives for `ask_brain`: only what it needs to speak and act."""
    out: dict = {"say": answer.say}
    if answer.facts:
        out["facts"] = answer.facts
    if answer.brief:
        out["brief"] = answer.brief
    if answer.refund_facts:
        out["refund_facts"] = [record.model_dump() for record in answer.refund_facts]
    if answer.topics:
        out["topics"] = list(answer.topics)
    if answer.terms:
        out["terms"] = answer.terms.model_dump(exclude_defaults=True)
    if answer.next_action != "none":
        out["next_action"] = answer.next_action
    if answer.proposal_id:
        out["proposal_id"] = answer.proposal_id
    if answer.handoff_reason:
        out["handoff_reason"] = answer.handoff_reason
    return out
