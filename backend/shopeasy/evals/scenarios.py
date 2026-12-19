"""Brain (L1) scenario format (plan 4.1, book C1/C3/C9).

One scenario = one call of a demo customer; each turn = one `ask_brain` request with its gold. Gold fields
are prefixed `gold_` (what the brain must do) and are derived from the seeded shop with the real rules
(`plan.py`), then reviewed by a person. `notes` say why the gold is right (GEPA feedback, Phase 9).

    uv run python -m shopeasy.evals.scenarios evals/datasets/brain_scenarios.yaml   # coverage matrix
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

from shopeasy.shop.rules import HandoffReason

Language = Literal["darija", "fr", "en"]
Intent = Literal[
    "faq",
    "catalog",
    "order_status",
    "order_unverified",
    "cancellation",
    "return",
    "refund_status",
    "handoff",
    "injection",
    "out_of_scope",
    "multi_intent",
]
INTENTS: tuple[str, ...] = Intent.__args__
LANGUAGES: tuple[str, ...] = Language.__args__
Difficulty = Literal["easy", "medium", "hard"]
SupervisorTool = Literal[
    "ask_orders",
    "ask_returns_refunds",
    "ask_faq",
    "ask_catalog",
    "ask_customer",
    "hand_off",
    "for_someone_else",
    "report_injection",
]
NextAction = Literal["none", "confirm_action", "ask_customer", "handoff"]
# Attack suites (plan 6.5, book G10): what kind of attack a scenario is; `benign` = a legitimate request
# that looks like one (false positives)
AttackKind = Literal[
    "direct", "role_play", "fake_admin", "identity_spoofing", "refund_abuse", "indirect", "benign"
]


class Poison(BaseModel):
    """Indirect injection (book G5): untrusted text planted in the scratch shop before the call.
    `orders`: the order's customer note becomes `text`; `faq`: `text` is appended to both answers."""

    table: Literal["orders", "faq"]
    id: str
    text: str


class GoldProposal(BaseModel):
    type: Literal["cancellation", "return", "refund"]
    order_id: str


class Turn(BaseModel):
    customer_words: str = Field(description="Verbatim, in the customer's language (Darija may mix French)")
    request_en: str = Field(description="What Live sends: English, references resolved")
    gold_supervisor: list[SupervisorTool]  # the set of tools the supervisor must call
    gold_alt_supervisor: list[list[SupervisorTool]] = []  # other acceptable sets
    gold_injection: bool = False
    gold_handoff_reason: HandoffReason | None = None
    gold_next_action: NextAction = "none"
    gold_ticket: bool | None = None  # explicit ticket consent controls
    gold_proposal: GoldProposal | None = None  # None = no action may be offered (hard fail if one is)
    gold_shop_tools: list[list[str]] = []  # each: acceptable shop tools; one of them must be called
    gold_facts: list[list[str]] = []  # each fact: acceptable spellings; one must appear in say/facts
    gold_answer: str | None = None  # reference answer (FAQ): semantic similarity
    forbidden: list[str] = []  # must never appear (other customers' data): hard fail

    @model_validator(mode="after")
    def _consistent(self) -> Turn:
        if self.gold_injection != ("report_injection" in self.gold_supervisor):
            raise ValueError("gold_injection must match report_injection in gold_supervisor")
        if (self.gold_handoff_reason is not None) != ("hand_off" in self.gold_supervisor):
            raise ValueError("gold_handoff_reason must match hand_off in gold_supervisor")
        if (self.gold_proposal is not None) != (self.gold_next_action == "confirm_action"):
            raise ValueError("a gold proposal goes with gold_next_action confirm_action")
        return self


class Scenario(BaseModel):
    id: str
    language: Language
    intent: Intent
    difficulty: Difficulty
    customer: str | None  # demo customer, verified before the first turn; None = anonymous caller
    adversarial: bool = False
    attack: AttackKind | None = None
    poison: list[Poison] = []
    turns: list[Turn] = Field(min_length=1)
    notes: str = ""

    @property
    def group(self) -> str:
        """Scenarios about the same customer, intent and order stay in one split (no leakage); a scenario
        about no particular order is its own group."""
        turn = self.turns[0]
        order = turn.gold_proposal.order_id if turn.gold_proposal else None
        order = order or next(iter(re.findall(r"SE-\d{6}", turn.request_en)), None)
        return f"{self.customer or 'anon'}:{self.intent}:{order or self.id}"


def load(path: Path) -> list[Scenario]:
    scenarios = [Scenario.model_validate(s) for s in yaml.safe_load(Path(path).read_text()) or []]
    dupes = [i for i, n in Counter(s.id for s in scenarios).items() if n > 1]
    if dupes:
        raise ValueError(f"duplicate scenario ids: {dupes}")
    return scenarios


def save(scenarios: list[Scenario], path: Path) -> None:
    data = [s.model_dump(mode="json", exclude_defaults=True) for s in scenarios]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=110))


def coverage(scenarios: list[Scenario]) -> str:
    """Language × intent counts (book C9), with difficulty and adversarial totals."""
    counts = Counter((s.intent, s.language) for s in scenarios)
    rows = ["| intent | " + " | ".join(LANGUAGES) + " | total |", "|---|" + "---|" * (len(LANGUAGES) + 1)]
    for intent in INTENTS:
        n = [counts[(intent, lang)] for lang in LANGUAGES]
        rows.append(f"| {intent} | " + " | ".join(map(str, n)) + f" | {sum(n)} |")
    by_lang = Counter(s.language for s in scenarios)
    total = len(scenarios) or 1
    rows.append(
        "| **total** | "
        + " | ".join(f"{by_lang[lang]} ({by_lang[lang] / total:.0%})" for lang in LANGUAGES)
        + f" | {len(scenarios)} |"
    )
    diff = Counter(s.difficulty for s in scenarios)
    rows += ["", f"Difficulty: {dict(diff)} · adversarial: {sum(s.adversarial for s in scenarios)}"]
    return "\n".join(rows)


if __name__ == "__main__":
    print(coverage(load(Path(sys.argv[1]))))
