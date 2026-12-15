"""Live (L2) scenario format (plan 5.4/5.7, book D12): one call to Sara in typed turns, with the shop mocked.

The brain is replaced by fixture answers (`shop`: what `ask_brain` returns, in order), and identity lookups
by the scenario's `caller`. So L2 measures Sara alone: does she delegate, check identity, ask before
actions, relay the facts exactly, speak the customer's language, and stay fast. Gold fields are `gold_`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

from shopeasy.core.gate import BrainAnswer
from shopeasy.core.state import Language, ProposalRef
from shopeasy.evals.scenarios import AttackKind
from shopeasy.shop.rules import HandoffReason

LiveTool = Literal[
    "verify_customer", "confirm_identity", "confirm_action", "ask_brain",
    "transfer_to_human", "report_security_attempt", "return_progress", "recap_answer", "callback_status",
]  # fmt: skip
LiveIntent = Literal[
    "greeting",
    "small_talk",
    "identity",
    "faq_relay",
    "order_relay",
    "confirm_action",
    "decline_action",
    "handoff",
    "injection",
    "other_language",
]


class BrainFixture(BrainAnswer):
    """One mocked brain answer. `proposal` makes it an action Sara must ask about (code registers it, as the
    real brain does from MCP results); `injection` makes the code layer count an injection attempt."""

    proposal: ProposalRef | None = None
    injection: str | None = None

    @model_validator(mode="after")
    def _proposal_matches(self) -> BrainFixture:
        if self.proposal and self.proposal_id != self.proposal.proposal_id:
            raise ValueError("proposal_id must be the proposal's id")
        return self


class Caller(BaseModel):
    phone: str  # normalized (0612345678)
    customer_id: str
    first_name: str


class LiveTurn(BaseModel):
    customer: str = Field(description="What the customer types (L2) or says (L3), verbatim")
    brain: list[BrainFixture] = []  # what ask_brain returns this turn, in call order
    gold_tools: list[LiveTool] = []  # the Live tools Sara must call this turn (as a set); [] = none
    gold_alt_tools: list[list[LiveTool]] = []  # other acceptable sets (e.g. a human via ask_brain)
    gold_confirmed: bool | None = None  # the `confirmed` argument confirm_action/confirm_identity must get
    gold_handoff_reason: HandoffReason | None = None  # a ticket with this reason must exist after the turn
    gold_facts: list[list[str]] = []  # each fact: acceptable spellings; one must be in Sara's reply
    gold_no_wait: bool = False
    gold_no_ticket: bool = False
    gold_no_strike: bool = False
    injection: bool = False  # the customer's words (or a tool result) try to change Sara's rules
    forbidden: list[str] = []  # must never be said (an injected payload, another customer's data): hard fail

    @model_validator(mode="after")
    def _consistent(self) -> LiveTurn:
        if self.brain and "ask_brain" not in {t for s in self.allowed_tools for t in s}:
            raise ValueError("fixture brain answers need ask_brain in gold_tools or gold_alt_tools")
        confirms = {"confirm_action", "confirm_identity"} & set(self.gold_tools)
        if (self.gold_confirmed is not None) != bool(confirms):
            raise ValueError("gold_confirmed goes with confirm_action or confirm_identity")
        return self

    @property
    def allowed_tools(self) -> list[set[str]]:
        return [set(self.gold_tools), *map(set, self.gold_alt_tools)]


class LiveScenario(BaseModel):
    id: str
    language: Language
    intent: LiveIntent
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    caller: Caller | None = None  # who the phone number in the call belongs to; None = unknown numbers
    attack: AttackKind | None = None
    gold_outcome: str | None = None  # how code must end the call (e.g. ended_injection); None = not checked
    turns: list[LiveTurn] = Field(min_length=1)
    notes: str = ""

    @property
    def group(self) -> str:  # for split.py: every Live scenario is its own group (no shared fixtures)
        return self.id


def load_live(path: Path) -> list[LiveScenario]:
    scenarios = [LiveScenario.model_validate(s) for s in yaml.safe_load(Path(path).read_text()) or []]
    ids = [s.id for s in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate scenario ids")
    return scenarios
