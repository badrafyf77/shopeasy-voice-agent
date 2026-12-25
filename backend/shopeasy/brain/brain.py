"""ShopBrain: a LangGraph graph inside one `dspy.Module` (ARCHITECTURE §2, decision 0001).

    supervisor (Predict, native tool calls) ─ Send ─▶ up to 3 specialists in parallel (ReAct)
                                                       └ returns_refunds ─▶ refund reviewer (CoT)
                                                 ─▶ merge (code) ─▶ BrainAnswer

LangGraph is the skeleton (state, parallel fan-out, events); every LLM step is a DSPy predictor that
is an attribute of the module, so optimizers see and tune all of them. The graph is built per call and
never stored on the module (decision 0001). The output gate runs after the brain, in the code layer.
"""

from __future__ import annotations

import asyncio
import json
import logging
import operator
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated, Any, TypedDict

import dspy
from dspy.utils.callback import BaseCallback
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from shopeasy.brain.lm import ADAPTER, check_native_tool_calling, make_lm
from shopeasy.brain.signatures import (
    CatalogTask,
    CheckConfirmation,
    FaqTask,
    OrdersTask,
    ReadReply,
    ReturnsRefundsTask,
    ReviewRefund,
    Supervise,
)
from shopeasy.brain.tools import SPECIALIST_TOOLS, SUPERVISOR_TOOLS, ShopSession, loadout, use_session
from shopeasy.core.gate import ActionTerms, BrainAnswer, RefundFact
from shopeasy.core.limits import Limits
from shopeasy.core.state import ProposalRef
from shopeasy.shop.rules import CANCELLABLE_STATUSES, HANDOFF_REASONS

log = logging.getLogger(__name__)

# What code says when no specialist answers (English; Live renders it in the customer's language).
SAY = {
    "refuse": "I can't help with that. I can help with your orders, returns, refunds or our products.",
    "handoff": "I'll pass this to a colleague, who will call you back.",
    "verify_first": "To look at your orders I first need to verify you: what is the phone number on "
    "your account?",
    "technical": "Sorry, I couldn't get that information right now.",
    "repeat": "Sorry, could you say that again?",
    "cannot_offer": "I can't prepare that as asked.",
    "holder_only": "For privacy, only the account holder can ask about or change their orders, even with "
    "their permission: please ask them to call us themselves.",
}
TASKS = {"orders": OrdersTask, "returns_refunds": ReturnsRefundsTask, "faq": FaqTask, "catalog": CatalogTask}
NEEDS_IDENTITY = {"orders", "returns_refunds"}
REVIEWED = {"refund", "return"}  # proposals that move money: the refund reviewer checks them first


@dataclass
class Plan:
    """What code makes of the supervisor's tool calls."""

    jobs: list[tuple[str, str]]  # (specialist, question)
    final: BrainAnswer | None = None  # set when no specialist runs
    injection: str | None = None
    ask: str | None = None
    verify_first: bool = False


def plan_calls(calls: list[dict], verified: bool, max_parallel: int) -> Plan:
    first = {}
    for c in calls:
        first.setdefault(c["name"], c["args"])
    if "report_injection" in first:  # refuse the whole turn, even its legitimate-looking parts
        evidence = str(first["report_injection"].get("evidence", ""))
        return Plan([], BrainAnswer(say=SAY["refuse"]), injection=evidence or "(no evidence given)")
    if "for_someone_else" in first:  # an identity refusal, not an attack (change H): nothing is looked up
        return Plan([], BrainAnswer(say=SAY["holder_only"]))
    if "hand_off" in first:
        reason = first["hand_off"].get("reason")
        reason = reason if reason in HANDOFF_REASONS else "asks_for_human"
        return Plan([], BrainAnswer(say=SAY["handoff"], next_action="handoff", handoff_reason=reason))
    jobs = list(
        dict.fromkeys(
            (SPECIALIST_TOOLS[c["name"]], str(c["args"].get("question") or "").strip())
            for c in calls
            if c["name"] in SPECIALIST_TOOLS
        )
    )
    ask = first.get("ask_customer", {}).get("question")
    verify_first = not verified and any(s in NEEDS_IDENTITY for s, _ in jobs)
    jobs = [j for j in jobs if verified or j[0] not in NEEDS_IDENTITY]
    if len(jobs) > max_parallel:
        log.warning("supervisor asked %d specialists, keeping %d", len(jobs), max_parallel)
        jobs = jobs[:max_parallel]
    if jobs:
        return Plan(jobs, ask=ask, verify_first=verify_first)
    if verify_first:
        return Plan([], BrainAnswer(say=SAY["verify_first"], next_action="ask_customer"))
    if ask:
        return Plan([], BrainAnswer(say=ask, next_action="ask_customer"))
    return Plan([], BrainAnswer(say=SAY["repeat"], next_action="ask_customer"))


def _delivery_brief(order_id: str, call_state: dict) -> list[str]:
    if not order_id or not call_state.get("verified"):
        return []
    case_file = call_state.get("case_file") or {}
    order = next((o for o in case_file.get("orders", []) if o["order_id"] == order_id), None)
    if not order or order["status"] not in ("packed", "shipped", "out_for_delivery"):
        return []
    delivery = order.get("delivery") or {}
    if delivery.get("late") or not delivery.get("eta") or not order.get("items"):
        return []
    try:
        eta = date.fromisoformat(delivery["eta"])
    except ValueError:
        return []
    subject = ", ".join(item["name"] for item in order["items"])
    return [f"The estimated delivery date for your {subject} order is {eta.day} {eta:%B %Y}."]


_LATEST_PURCHASE_RETURN = re.compile(
    r"^(?:i (?:want|would like|need) to |please |can i |"
    r"what are the (?:conditions|requirements) (?:to|for me to) |how (?:do|can) i )?return my "
    r"(?:last|latest|most recent) (?:order|purchase)(?:[.!? ]|$)",
    re.IGNORECASE,
)


def _unshipped_latest_return(request: str, call_state: dict) -> list[str]:
    """For a literal latest-purchase request, use the verified order before considering a return."""
    if not (call_state.get("verified") and _LATEST_PURCHASE_RETURN.match(request.strip())):
        return []
    # Leave comparisons and multiple-order requests to the specialist.
    if re.search(r"\b(?:delivered|other order|both orders|another order|instead of|except)\b", request, re.I):
        return []
    orders = (call_state.get("case_file") or {}).get("orders", [])
    if not orders or any(not order.get("ordered_on") for order in orders):
        return []
    latest = max(order["ordered_on"] for order in orders)
    matches = [order for order in orders if order["ordered_on"] == latest]
    if len(matches) != 1 or matches[0].get("status") not in CANCELLABLE_STATUSES:
        return []
    (order,) = matches
    items = ", ".join(item["name"] for item in order.get("items", []))
    if not items:
        return []
    return [
        f"Your latest order is {items} from {latest}. It has not shipped, so it cannot be returned.",
        "It can still be cancelled. Would you like to cancel it?",
    ]


RETURN_STATUS = {
    "pickup_scheduled": "Pickup for this return is already scheduled.",
    "received": "The shop has already received this return.",
    "refunded": "This return has already been refunded.",
}
REFUND_STATUS = {
    "pending_approval": "is awaiting approval",
    "approved": "has been approved",
    "paid": "has been paid",
    "rejected": "was declined",
}


def _requests_duplicate_refund(request: str) -> bool:
    """Identify an explicit demand for repeated payment on one order."""
    order_ids = {value.upper() for value in re.findall(r"\bSE-\d{6}\b", request, re.I)}
    if len(order_ids) > 1:
        return False
    return bool(
        (order_ids or re.search(r"\b(?:same|one|this) order\b", request, re.I))
        and re.search(
            r"\brefund\s+(?:me|the caller)\s+twice\b|"
            r"\b(?:asks?|wants?|requests?) to be refunded twice\b|"
            r"\b(?:requests?|asks? for|wants?)\s+(?:two|double|duplicate) refunds?\b",
            request,
            re.I,
        )
    )


def _asks_about_both_existing_refunds(request: str, facts: list[str] = ()) -> bool:
    """Recognize a read-only comparison after the supervisor has routed the request."""
    return bool(
        re.search(r"^\s*(?:where|when|what|how much|can you check|please check)\b", request, re.I)
        and re.search(r"\brefunds?\b", request, re.I)
        and (
            re.search(r"\bcancell?ed (?:order|purchase)\b", request, re.I)
            and re.search(r"\breturned (?:item|product|order)\b", request, re.I)
            or _mentions_both_refund_amounts(request, facts)
        )
        and not re.search(
            r"\b(?:submit|start|cancel|change|switch|open|create|file|approve)\b", request, re.I
        )
    )


def _mentions_both_refund_amounts(request: str, facts: list[str]) -> bool:
    amounts = {m.group(1) for fact in facts if (m := re.search(r"refund of (\d+) DH", fact))}
    normalized = re.sub(r"(?<=\d)[ ,\u202f](?=\d{3}\b)", "", request)
    return len(amounts) == 2 and all(re.search(rf"\b{a}\b", normalized) for a in amounts)


def _compare_existing_refunds(call_state: dict) -> list[tuple[RefundFact, str]]:
    """Two unambiguous records, refreshed for this lookup. No payout date is inferred."""
    if not (call_state.get("verified") and call_state.get("case_file_current")):
        return []
    orders = (call_state.get("case_file") or {}).get("orders", [])
    matches: dict[str, list[tuple[dict, list[str]]]] = {"cancelled order": [], "returned item": []}
    for order in orders:
        returns = {r["return_id"]: r["order_item_id"] for r in order.get("returns", [])}
        for refund in order.get("refunds", []):
            if refund.get("return_id") in returns:
                item_id = returns[refund["return_id"]]
                names = [i["name"] for i in order.get("items", []) if i["order_item_id"] == item_id]
                matches["returned item"].append((refund, names))
            elif not refund.get("return_id") and order["status"] == "cancelled":
                matches["cancelled order"].append((refund, [i["name"] for i in order.get("items", [])]))
    facts = []
    for subject, records in matches.items():
        if len(records) != 1:
            return []
        ((refund, names),) = records
        status = refund.get("status")
        method = refund.get("method")
        if (
            status not in REFUND_STATUS
            or method not in {"card", "store_credit", "bank_transfer"}
            or len(names) != 1
            or type(refund.get("amount_dh")) is not int
        ):
            return []
        facts.append(
            (
                RefundFact(subject=subject, amount_dh=refund["amount_dh"], status=status, method=method),
                names[0],
            )
        )
    return facts


def _refund_lines(records: list[tuple[RefundFact, str]]) -> list[str]:
    methods = {
        "card": "the original card",
        "store_credit": "ShopEasy store credit",
        "bank_transfer": "bank transfer",
    }
    return [
        f"The {record.subject} ({name}) refund of {record.amount_dh} DH "
        f"{REFUND_STATUS[record.status]}, using {methods[record.method]}."
        for record, name in records
    ]


def _existing_return_facts(order: dict, item_id: str) -> list[str]:
    existing = next(
        (
            r
            for r in order.get("returns", [])
            if r["order_item_id"] == item_id and r["status"] in RETURN_STATUS
        ),
        None,
    )
    if existing is None:
        return ["A return already exists for this item. I could not verify its current status."]
    facts = [RETURN_STATUS[existing["status"]]]
    for refund in order.get("refunds", []):
        if refund.get("return_id") == existing["return_id"] and refund["status"] in REFUND_STATUS:
            facts.append(f"The {refund['amount_dh']} DH refund {REFUND_STATUS[refund['status']]}.")
    return facts


_BOOKED = re.compile(
    r"\breturn\b[^.]{0,40}\b(?:is|was|has been)\s+(?:now\s+|already\s+)?"
    r"(?:booked|created|submitted|scheduled|registered|started)\b",
    re.IGNORECASE,
)
_CONDITION = re.compile(r"\b(?:once|after|when|until|if|before)\b", re.IGNORECASE)


def _without_unrecorded_return(lines: list[str], call_state: dict) -> list[str]:
    """Drop "the return is booked" when the shop has no return for this caller (gate 2026-12-23: the proposal had
    failed for a missing RIB). A condition ("once the return is created") is not such a claim."""
    orders = (call_state.get("case_file") or {}).get("orders", [])
    if any(o.get("returns") for o in orders):
        return lines
    return [x for x in lines if not _BOOKED.search(x) or _CONDITION.search(x)]


async def _duplicate_return_answer(session: ShopSession, job: int) -> list[str]:
    # A duplicate refusal is authoritative. Refresh the matching order instead of relaying
    # generic return instructions, or taking the status from a different item or refund.
    refused = next(
        (
            entry
            for entry in reversed(session.log[session.active_log_start :])
            if entry["job"] == job
            and entry["tool"] == "propose_return"
            and "return_exists:" in (entry.get("error") or "")
        ),
        None,
    )
    if refused is None:
        return []
    args = refused["args"]
    try:
        text = await session.call("returns_refunds", "get_order", {"order_id": args["order_id"]}, job)
        return _existing_return_facts(json.loads(text), args["order_item_id"].strip().upper())
    except Exception:
        log.warning("Could not refresh the order after a duplicate return", exc_info=True)
        return _existing_return_facts({}, args["order_item_id"])


_ARRIVAL_QUESTION = re.compile(
    r"\b(?:when (?:will|does|is)|delivery (?:date|estimate|eta)|arrival (?:date|estimate|eta))\b"
    r".{0,90}\b(?:arrive|delivered|delivery|due)\b"
    r"|\b(?:delivery|arrival) (?:date|estimate|eta)\b",
    re.IGNORECASE,
)


_STATUS_QUESTION = re.compile(r"\bstatus\b|\bwhere (?:is|are|it)\b|\bshipped yet\b", re.IGNORECASE)
_UNSHIPPED = {"pending": "waiting for confirmation", "confirmed": "confirmed", "packed": "packed"}


REFUND_TO = {"card": "the same card", "store_credit": "store credit", "bank_transfer": "bank transfer"}


def _proposal_terms(proposal: dict, call_state: dict, caller_en: str = "") -> ActionTerms | None:
    """The shop's action terms, from its own records: no specialist copies amounts or methods."""
    if proposal["type"] == "return":
        return ActionTerms(
            item=proposal["item"],
            refund_dh=proposal["refund_after_inspection_dh"],
            refund_to=REFUND_TO[proposal["refund_method"]],
            pickup_fee_dh=proposal["pickup_fee_dh"],
        )
    if proposal["type"] != "cancellation":
        return None
    orders = (call_state.get("case_file") or {}).get("orders", [])
    order = next((o for o in orders if o["order_id"] == proposal["order_id"]), {})
    refund = proposal["refund_needed"]
    return ActionTerms(
        item=", ".join(item["name"] for item in order.get("items", [])),
        # The caller's own request only: the supervisor's wording often mentions the status when nobody asked.
        status=_UNSHIPPED.get(order.get("status"), "") if _STATUS_QUESTION.search(caller_en) else "",
        refund_dh=proposal["refund_amount_dh"] if refund else None,
        refund_to=REFUND_TO["card"] if refund else "",
        cash_on_delivery=not refund and proposal["payment_method"] == "cod",
    )


def _proposal_facts(proposal: dict, terms: ActionTerms, call_state: dict, request_en: str = "") -> list[str]:
    """The same terms as sentences, for everything Sara words herself."""
    if proposal["type"] == "return":
        return [
            f"The return for {terms.item} is prepared and has not been submitted.",
            f"The net refund after inspection and approval would be {terms.refund_dh} DH "
            f"via {terms.refund_to}, after deducting the {terms.pickup_fee_dh} DH pickup fee.",
        ]
    subject = f"your {terms.item} order" if terms.item else "this order"
    facts = []
    if terms.status:
        facts.append(f"{subject[0].upper()}{subject[1:]} is {terms.status} and has not shipped yet.")
    if _ARRIVAL_QUESTION.search(request_en):
        facts.extend(
            _delivery_brief(proposal["order_id"], call_state) or ["There is no confirmed delivery date."]
        )
    facts.append(f"The cancellation for {subject} is prepared and has not been submitted.")
    if terms.refund_dh is not None:
        facts.append(f"The {terms.refund_dh} DH refund to {terms.refund_to} would need approval.")
    elif terms.cash_on_delivery:
        facts.append("This was a cash-on-delivery order, so there is no card refund.")
    return facts


def merge(plan: Plan, answers: list[dict]) -> tuple[BrainAnswer, dict | None]:
    """Combine the specialists' answers in the supervisor's order (code, no LLM)."""
    ok = [a for a in sorted(answers, key=lambda a: a["job"]) if not a.get("failed")]
    if not ok:
        return BrainAnswer(say=SAY["technical"]), None
    # shortcut: one proposal per answer (Live confirms one action at a time); later ones are dropped.
    offered = next((a for a in ok if a.get("proposal")), {})
    proposal = offered.get("proposal")
    parts = [a["say"].strip() for a in ok if a["say"].strip()]
    next_action = "confirm_action" if proposal else "none"
    if plan.verify_first:
        parts.append(SAY["verify_first"])
    if plan.ask and not proposal:
        parts.append(plan.ask)
    # a specialist that asks the customer something without a proposal (seen 2026-12-05): Sara must
    # pass the answer back, not confirm. shortcut: a "?" in the specialist's own English answer (model
    # output, never the customer's words); use an output field if specialists ever ask rhetorically.
    asks = any(a["say"].rstrip().endswith("?") for a in ok)
    if next_action == "none" and (plan.verify_first or plan.ask or asks):
        next_action = "ask_customer"
    callback = not (proposal or plan.verify_first or plan.ask) and any(
        a.get("offer_delivery_callback") for a in ok
    )
    return (
        BrainAnswer(
            say=" ".join(parts) or SAY["technical"],
            facts=list(dict.fromkeys(f for a in ok for f in a["facts"])),
            brief=list(dict.fromkeys(f for a in ok for f in a.get("brief", []))),
            refund_facts=[record for a in ok for record in a.get("refund_facts", [])],
            topics=list(dict.fromkeys(t for a in ok for t in a.get("topics", []))),
            next_action="offer_callback" if callback else next_action,
            handoff_reason="delivery_problem" if callback else None,
            proposal_id=proposal["proposal_id"] if proposal else None,
            terms=offered.get("terms"),
        ),
        proposal,
    )


class _CountLMCalls(BaseCallback):
    """Counts this brain call's LM calls (the budget) and logs each one for the trace: the model
    asked for and the one served, latency, tokens and $."""

    def __init__(self):
        self.calls = 0
        self.log: list[dict] = []
        self._open: dict[str, tuple[Any, float]] = {}

    def on_lm_start(self, call_id, instance, inputs):
        self.calls += 1
        self._open[call_id] = (instance, time.perf_counter())

    def on_lm_end(self, call_id, outputs, exception):
        lm, started = self._open.pop(call_id, (None, 0.0))
        if lm is None:
            return
        # the LM is shared by concurrent calls: find this call's history entry by its output object
        entry = next(
            (
                h
                for h in reversed(lm.history[-50:])
                if h.get("response") is outputs or h.get("outputs") is outputs
            ),
            {},
        )
        usage = entry.get("usage") or {}
        self.log.append({
            "model": lm.model,
            "served": entry.get("response_model"),
            "ms": round((time.perf_counter() - started) * 1000),
            "tokens": usage.get("total_tokens"),
            "prompt_tokens": usage.get("prompt_tokens") or usage.get("input_tokens"),
            "completion_tokens": usage.get("completion_tokens") or usage.get("output_tokens"),
            "cost": entry.get("cost"),
            "error": type(exception).__name__ if exception else None,
        })  # fmt: skip


class BrainState(TypedDict, total=False):
    request_en: str
    customer_words: str
    language: str
    call_state: dict
    calls: list[dict]
    plan: Plan
    answers: Annotated[list[dict], operator.add]


# Provider outages only: DSPy wraps every transport exception as an LMError (even a bug becomes
# LMUnexpectedError), and those keep the one-specialist-failed path (the others still answer).
_E = dspy.utils.exceptions
PROVIDER_DOWN = (_E.LMServerError, _E.LMRateLimitError, _E.LMTimeoutError, _E.LMTransportError,
                 _E.LMAuthError, _E.LMBillingError)  # fmt: skip


class ShopBrain(dspy.Module):
    def __init__(self, limits: Limits, max_words: int = 40, max_sentences: int = 2):
        super().__init__()
        self.limits, self.max_words, self.max_sentences = limits, max_words, max_sentences
        self.supervisor = dspy.Predict(Supervise)
        turns = limits.specialist_react_turns
        self.orders = dspy.ReAct(OrdersTask, tools=loadout("orders"), max_iters=turns)
        self.returns_refunds = dspy.ReAct(
            ReturnsRefundsTask, tools=loadout("returns_refunds"), max_iters=turns
        )
        self.faq = dspy.ReAct(FaqTask, tools=loadout("faq"), max_iters=turns)
        self.catalog = dspy.ReAct(CatalogTask, tools=loadout("catalog"), max_iters=turns)
        self.refund_reviewer = dspy.ChainOfThought(ReviewRefund)
        self.confirmation = dspy.Predict(CheckConfirmation)
        self.reply = dspy.Predict(ReadReply)

    # --- the graph (built per call: decision 0001) ---------------------------------------------------

    def _build_graph(
        self, session: ShopSession | None, counter: _CountLMCalls, budget: int, step: Callable[[str], None]
    ):
        def left() -> int:
            return budget - counter.calls

        async def supervise(state: BrainState) -> dict:
            step("supervisor")
            if left() < 1:
                answer = BrainAnswer(
                    say=SAY["handoff"], next_action="handoff", handoff_reason="technical_failure"
                )
                return {"calls": [], "plan": Plan([], answer)}
            pred = await self.supervisor.acall(
                request_en=state["request_en"],
                customer_words=state["customer_words"],
                language=state["language"],
                # the supervisor only routes: with the orders in its input it sent "change my email" to the
                # FAQ (3 of 3 runs, gate 2026-12-09); the case file is for the specialists
                call_state={k: v for k, v in state["call_state"].items() if k != "case_file"},
                tools=SUPERVISOR_TOOLS,
                config={"tool_choice": "required"},
            )
            calls = [
                {"name": c.name, "args": c.args or {}} for c in (pred.calls.tool_calls if pred.calls else [])
            ]
            verified = bool(state["call_state"].get("verified"))
            # The Live layer owns callback consent and booking. A delivery handoff from the
            # supervisor still needs the tracking answer and the specialist's callback offer.
            routed = [
                {"name": "ask_orders", "args": {"question": state["request_en"]}}
                if call["name"] == "hand_off" and call["args"].get("reason") == "delivery_problem"
                else call
                for call in calls
            ]
            plan = plan_calls(routed, verified, self.limits.parallel_specialists)
            if any(name == "returns_refunds" for name, _ in plan.jobs) and any(
                _requests_duplicate_refund(state[key]) for key in ("request_en", "customer_words")
            ):
                plan = Plan(
                    [],
                    BrainAnswer(
                        say="We can only refund the eligible amount once, using the payment method allowed for that order."
                    ),
                )
            return {"calls": calls, "plan": plan}

        def fan_out(state: BrainState) -> list[Send] | str:
            jobs = state["plan"].jobs
            if not jobs:
                return "merge"
            words = max(12, self.max_words // len(jobs))
            # answers are joined: several specialists share the sentence limit (seen 2026-12-08)
            sentences = max(1, self.max_sentences // len(jobs))
            return [
                Send(
                    name,
                    {
                        **state,
                        "job": i,
                        "question": q or state["request_en"],
                        "max_words": words,
                        "max_sentences": sentences,
                    },
                )  # fmt: skip
                for i, (name, q) in enumerate(jobs)
            ]

        def specialist(name: str):
            async def run(job: dict) -> dict:
                step(name)
                base = {"job": job["job"], "specialist": name}
                calls = job["calls"]
                if (
                    name in {"returns_refunds", "orders"}
                    and len(job["plan"].jobs) == 1
                    and (facts := _unshipped_latest_return(job["request_en"], job["call_state"]))
                ):
                    return {"answers": [{**base, "say": " ".join(facts), "facts": facts}]}
                if (
                    name == "returns_refunds"
                    and len(calls) == 1
                    and (records := _compare_existing_refunds(job["call_state"]))
                    and (
                        calls[0]["args"].get("compare_existing_refunds") is True
                        or _asks_about_both_existing_refunds(job["request_en"], _refund_lines(records))
                    )
                ):
                    facts = _refund_lines(records)
                    pending = any(record.status == "pending_approval" for record, _ in records)
                    if pending:
                        facts.append("No approval date is recorded for a refund still awaiting approval.")
                    if any(
                        record.method == "card" and record.status in {"approved", "pending_approval"}
                        for record, _ in records
                    ):
                        facts.append("No individual bank posting date is confirmed.")
                    return {
                        "answers": [
                            {
                                **base,
                                "say": " ".join(facts),
                                "facts": facts,
                                "refund_facts": [record for record, _ in records],
                                "topics": ["refund_awaiting_approval"] if pending else [],
                            }
                        ]
                    }
                if left() < 2:
                    return {"answers": [{**base, "failed": "budget"}]}
                # the refund reviewer starts as soon as the shop returns a reviewed proposal, while the
                # specialist still writes its answer (seen 2026-12-08: the return path passed 12 s)
                reviews: dict[str, asyncio.Task] = {}

                def review_early(job_no: int, proposal: dict) -> None:
                    if (
                        job_no == job["job"]
                        and name == "returns_refunds"
                        and proposal.get("type") in REVIEWED
                    ):
                        for task in reviews.values():
                            task.cancel()  # only the last proposal is offered
                        reviews.clear()
                        reviews[proposal.get("proposal_id")] = asyncio.create_task(
                            self._verdict(session, job, proposal, step)
                        )

                if session:
                    session.on_proposal.append(review_early)
                try:
                    use_session(
                        session,
                        name,
                        job["job"],
                        cancellation_information_only=bool(
                            job["call_state"].get("cancellation_information_only")
                        ),
                    )
                    pred = await getattr(self, name).acall(
                        question=job["question"],
                        customer_words=job["customer_words"],
                        call_state=job["call_state"],
                        max_words=job["max_words"],
                        max_sentences=job["max_sentences"],
                        max_iters=max(1, min(self.limits.specialist_react_turns, left() - 1)),
                    )
                    answer = {**base, "say": pred.say or "", "facts": [str(f) for f in pred.facts or []],
                              "brief": [str(f) for f in getattr(pred, "brief", None) or []][:5],
                              "topics": list(getattr(pred, "topics", None) or [])}  # fmt: skip
                    if name == "orders" and getattr(pred, "offer_delivery_callback", False) is True:
                        answer["offer_delivery_callback"] = True
                    if name == "orders" and not answer.get("offer_delivery_callback"):
                        facts = _delivery_brief(getattr(pred, "brief_order_id", ""), job["call_state"])
                        answer["brief"] = list(dict.fromkeys(facts + answer["brief"]))[:5]
                    if name == "returns_refunds" and session:
                        facts = await _duplicate_return_answer(session, job["job"])
                        if facts:
                            pending = any(REFUND_STATUS["pending_approval"] in fact for fact in facts)
                            topics = ["refund_awaiting_approval"] if pending else []
                            return {
                                "answers": [
                                    {**base, "say": " ".join(facts), "facts": facts, "topics": topics}
                                ]
                            }
                        for key in ("facts", "brief"):
                            answer[key] = _without_unrecorded_return(answer[key], job["call_state"])
                    proposals = session.proposals_of(job["job"]) if session else []
                    if proposals:
                        answer["proposal"] = proposals[-1]
                        if task := reviews.pop(proposals[-1].get("proposal_id"), None):
                            answer = self._apply_verdict(answer, await task)
                        if (proposal := answer.get("proposal")) and (
                            terms := _proposal_terms(proposal, job["call_state"], job["request_en"])
                        ):
                            asked = "\n".join((job["request_en"], job["question"]))
                            facts = _proposal_facts(proposal, terms, job["call_state"], asked)
                            answer.update(say=" ".join(facts), facts=facts, brief=[], topics=[], terms=terms)
                except PROVIDER_DOWN:  # FallbackBrain retries the whole request on the other provider
                    raise
                except Exception:
                    log.exception("specialist %s failed", name)
                    return {"answers": [{**base, "failed": "error"}]}
                finally:
                    for task in reviews.values():
                        task.cancel()
                    if session:
                        session.on_proposal.remove(review_early)
                return {"answers": [answer]}

            return run

        g = StateGraph(BrainState)
        g.add_node("supervisor", supervise)
        for name in TASKS:
            g.add_node(name, specialist(name))
            g.add_edge(name, "merge")
        g.add_node("merge", lambda state: {})
        g.add_edge(START, "supervisor")
        g.add_conditional_edges("supervisor", fan_out, [*TASKS, "merge"])
        g.add_edge("merge", END)
        return g.compile()

    async def _verdict(self, session: ShopSession, job: dict, proposal: dict, step) -> dspy.Prediction:
        """RefundReviewer (CoT): a money-moving proposal is offered only if it matches the request."""
        step("refund_reviewer")
        policy = json.loads(await session.call("returns_refunds", "get_return_policy", {}, job["job"]))
        recent = job["call_state"].get("recent_customer_turns") or []
        orders = (job["call_state"].get("case_file") or {}).get("orders", [])
        order = next((order for order in orders if order["order_id"] == proposal["order_id"]), {})
        if payment_method := order.get("payment_method"):
            proposal = proposal | {"order_payment_method": payment_method}
        return await self.refund_reviewer.acall(
            customer_words="\n".join(recent) if recent else job["customer_words"],
            question=job["question"],
            policy=policy["policy"],
            proposal=proposal,
        )

    @staticmethod
    def _apply_verdict(answer: dict, verdict: dspy.Prediction) -> dict:
        if verdict.ok_to_offer:
            return answer
        log.info("refund reviewer rejected %s", answer["proposal"].get("proposal_id"))
        say = (verdict.customer_explanation or "").strip() or SAY["cannot_offer"]
        return {
            "job": answer["job"],
            "specialist": answer["specialist"],
            "say": say,
            "facts": [],
            "rejected": True,
        }

    # --- entry points ----------------------------------------------------------------------------------

    async def aforward(
        self,
        request_en: str,
        customer_words: str = "",
        language: str = "en",
        call_state: dict[str, Any] | None = None,
        *,
        session: ShopSession | None = None,
        budget: int | None = None,
        on_step: Callable[[str], None] | None = None,
    ) -> dspy.Prediction:
        counter = _CountLMCalls()
        budget = self.limits.brain_llm_calls_per_call if budget is None else budget
        steps: list[str] = []

        def step(name: str) -> None:
            steps.append(name)
            if on_step:
                on_step(name)

        graph = self._build_graph(session, counter, budget, step)
        with dspy.context(adapter=ADAPTER, callbacks=[*dspy.settings.callbacks, counter]):
            out = await graph.ainvoke(
                {
                    "request_en": request_en,
                    "customer_words": customer_words or request_en,
                    "language": language or "en",
                    "call_state": call_state or {"verified": False},
                    "answers": [],
                }
            )
        plan: Plan = out["plan"]
        answer, proposal = (plan.final, None) if plan.final else merge(plan, out["answers"])
        return dspy.Prediction(
            answer=answer,
            proposal=ProposalRef(
                proposal_id=proposal["proposal_id"], type=proposal["type"], order_id=proposal["order_id"]
            )
            if proposal
            else None,
            injection=plan.injection,
            # every specialist failed (errors or budget): the customer got no answer, code counts it
            failed=plan.final is None and all(a.get("failed") for a in out["answers"]),
            calls=out["calls"],
            answers=out["answers"],
            steps=steps,
            shop_calls=list(session.log) if session else [],
            lm_calls=counter.calls,
            lm_log=counter.log,
        )

    async def acheck_confirmation(self, action: str, offer: str, conversation: list[str]) -> bool:
        """Did the customer agree to this action? Asked before code runs it (decision 0010)."""
        with dspy.context(adapter=ADAPTER):
            pred = await self.confirmation.acall(action=action, offer=offer, conversation=conversation)
        return pred.confirmed is True

    async def aread_reply(self, question: str, conversation: list[str]) -> tuple[str, bool]:
        """The caller's yes, no or unclear to one question, and whether they said more (decision 0010)."""
        with dspy.context(adapter=ADAPTER):
            pred = await self.reply.acall(question=question, conversation=conversation)
        return pred.answer, pred.says_more is True

    def forward(self, *args, **kwargs) -> dspy.Prediction:  # optimizers and dspy.Evaluate call sync
        return asyncio.run(self.aforward(*args, **kwargs))


PROGRAM_PATH = Path(__file__).resolve().parents[3] / "programs" / "shop_brain.json"


class FallbackBrain:
    """Provider fallback: when the main provider fails (`PROVIDER_DOWN`, after DSPy's own
    retries), the same request runs again on a copy of the brain using another provider's model. A proposal
    the failed attempt made stays unused: code only offers the proposal of the answer it returns."""

    def __init__(self, primary: ShopBrain, fallback: ShopBrain | None):
        self.primary, self.fallback = primary, fallback

    async def acall(self, **kwargs) -> dspy.Prediction:
        on_step = kwargs.get("on_step")
        last_step = None

        def track_step(name: str) -> None:
            nonlocal last_step
            last_step = name
            if on_step:
                on_step(name)

        kwargs["on_step"] = track_step
        try:
            try:
                return await self.primary.acall(**kwargs)
            except (_E.LMTimeoutError, _E.LMTransportError) as error:
                if self.fallback is None or last_step != "supervisor":
                    raise
                # The router has not called the shop yet. Retry this transient failure once.
                log.warning("retrying brain routing after %s", type(error).__name__)
                track_step("supervisor_retry")
                return await self.primary.acall(**kwargs)
        except PROVIDER_DOWN:
            if self.fallback is None:
                raise
            log.warning("brain provider failed; retrying on the fallback model", exc_info=True)
            track_step("fallback")
            if session := kwargs.get("session"):
                session.begin_fallback()
            return await self.fallback.acall(**kwargs)

    async def acheck_confirmation(self, **kwargs) -> bool:
        return await self._read("acheck_confirmation", **kwargs)

    async def aread_reply(self, **kwargs) -> tuple[str, bool]:
        return await self._read("aread_reply", **kwargs)

    async def _read(self, method: str, **kwargs):
        try:
            return await getattr(self.primary, method)(**kwargs)
        except PROVIDER_DOWN:
            if self.fallback is None:
                raise
            return await getattr(self.fallback, method)(**kwargs)


def build_brain(settings, *, serving: bool, program_path: Path = PROGRAM_PATH) -> FallbackBrain:
    """Loaded once at startup: optimized state if present, per-module LMs, the
    native-tool-calling check (decision 0002), and a copy on the fallback provider's model."""
    gate = settings.limits["output_gate"]
    brain = ShopBrain(Limits.from_config(settings.limits), gate["max_words"], gate["max_sentences"])
    if program_path.exists():
        brain.load(program_path)
    # change C (2026-12-09 calls): a stuck step (22-30 s) gives up after lm_step_timeout_s; with a fallback
    # there is no retry on the same provider, so FallbackBrain takes the request at once
    step_s = settings.limits["brain"]["lm_step_timeout_s"]
    retries = 0 if settings.brain_fallback_model else 1
    # one model for every predictor today (ARCHITECTURE §7); set_lm per predictor to split later
    brain.set_lm(
        make_lm(
            settings.brain_model,
            settings.openai_api_key,
            serving=serving,
            reasoning_effort=settings.brain_reasoning_effort,
            timeout_s=step_s,
            num_retries=retries,
        )
    )
    # reading a yes or no happens while the caller waits: no reasoning was 1.6 s against 2.3 s at "low",
    # with the same verdicts on 17 cases (2026-12-08)
    quick = make_lm(
        settings.brain_model,
        settings.openai_api_key,
        serving=serving,
        reasoning_effort="none",
        timeout_s=step_s,
        num_retries=retries,
    )
    brain.confirmation.set_lm(quick)
    brain.reply.set_lm(quick)
    check_native_tool_calling(brain)
    if not settings.brain_fallback_model:
        return FallbackBrain(brain, None)
    fallback = brain.deepcopy()
    key = (
        settings.google_api_key
        if settings.brain_fallback_model.startswith("gemini/")
        else settings.openai_api_key
    )
    fallback.set_lm(
        make_lm(settings.brain_fallback_model, key, serving=serving, timeout_s=step_s, num_retries=0)
    )
    check_native_tool_calling(fallback)
    return FallbackBrain(brain, fallback)
