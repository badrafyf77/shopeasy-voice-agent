"""Stage evaluators (plan 15.3, EVALS-DESIGN §6, ch8): code checks that find *where* a call broke. Free, so they
run on every call. Each returns its findings as short strings (empty means no finding).

Tool calls in 4 stages (selection, arguments, execution, handling) and each agent apart:
- `identity_first`: no account tool runs before the caller's identity is confirmed (tool order).
- `route_known`: the supervisor routes only to its own tools.
- `authorized_tools`: each shop tool is in the loadout of a specialist that ran that turn (MCP scope).
- `own_orders`: every `order_id` a shop tool got is one of the caller's orders (the case file): arguments.
- `tool_errors`: a shop tool that errored (a shop rule saying no is not an error), or a search that came back empty (execution, silent empty results).
- `write_after_yes`: write tools, checked harder. A `confirm_action` that ran must follow a proposal the brain
  prepared and a caller turn after it, and its code check must say confirmed. A ticket needs a valid reason.
- `relayed`: an answered `ask_brain` is followed by a Sara line before the caller speaks again (handling).
"""

from __future__ import annotations

import json
import re

from shopeasy.brain.tools import LOADOUTS, SPECIALIST_TOOLS, SUPERVISOR_TOOLS
from shopeasy.observability.trace import SEARCH_TOOLS

ROUTES = {t.name for t in SUPERVISOR_TOOLS}
ACCOUNT_TOOLS = {t for name in ("orders", "returns_refunds") for t in LOADOUTS[name]} - {
    "search_docs",
    "get_return_policy",
}
REFUSAL = re.compile(r"Error executing tool \w+: [a-z_]+: ")  # a shop rule said no (ShopError): not a failure


def identity_first(trace: dict) -> list[str]:
    """No account tool (orders, returns, proposals) runs before the caller's identity is confirmed. General
    questions (FAQ, products) may go to the brain first."""
    verified = False
    out = []
    for step in trace["steps"]:
        data = step["data"]
        if step["kind"] == "tool_call" and data.get("tool") == "confirm_identity":
            verified = data.get("status") == "verified"
        if step["kind"] == "brain_turn" and not verified:
            for call in data.get("shop_calls") or []:
                if call["tool"] in ACCOUNT_TOOLS:
                    out.append(f"turn {step['turn']}: {call['tool']} ran before identity was confirmed")
    return out


def route_known(trace: dict) -> list[str]:
    return [f"turn {b['turn']}: route to unknown tool {r['name']}" for b in trace["brain_turns"]
            for r in b.get("route") or [] if r.get("name") not in ROUTES]  # fmt: skip


def authorized_tools(trace: dict) -> list[str]:
    out = []
    for b in trace["brain_turns"]:
        specialists = set(b.get("specialists") or [])
        specialists.update(SPECIALIST_TOOLS.get(r.get("name")) for r in b.get("route") or [])
        if b.get("unfinished"):  # a timeout loses the graph result, but the started nodes were recorded
            specialists.update(step for step in b.get("graph_steps") or [] if step in LOADOUTS)
        allowed = {tool for name in specialists for tool in LOADOUTS.get(name, ())}
        for call in b.get("shop_calls") or []:
            name = call.get("specialist")
            if name:
                if name in specialists and call["tool"] in LOADOUTS.get(name, ()):
                    continue
                owner = f"routed specialist {name}"
            else:  # older traces have only the tool name
                if call["tool"] in allowed:
                    continue
                owner = "any routed specialist"
            out.append(f"turn {b['turn']}: {call['tool']} not in the loadout of {owner}")
    return out


def own_orders(trace: dict) -> list[str]:
    mine = None
    out = []
    for step in trace["steps"]:
        data = step["data"]
        if step["kind"] == "tool_call" and data.get("tool") == "confirm_identity":
            mine = None
        if step["kind"] == "case_file":
            mine = data.get("orders")
        if step["kind"] != "brain_turn":
            continue
        for call in data.get("shop_calls") or []:
            order = (call.get("args") or {}).get("order_id")
            if order and (mine is None or order not in mine):
                why = (
                    "ownership unknown (missing case file)"
                    if mine is None
                    else "not one of the caller's orders"
                )
                out.append(f"turn {step['turn']}: {call['tool']} on {order}, {why}")
    return out


def tool_errors(trace: dict) -> list[str]:
    out = []
    for b in trace["brain_turns"]:
        for c in b.get("shop_calls") or []:
            if c.get("error") and not REFUSAL.match(str(c["error"])):
                out.append(f"turn {b['turn']}: {c['tool']} error: {str(c['error'])[:80]}")
            elif c["tool"] in SEARCH_TOOLS:
                try:
                    body = json.loads(c.get("output") or "null")
                except ValueError:
                    continue
                rows = body.get("passages", body.get("results")) if isinstance(body, dict) else body
                if rows == [] or rows is None and body in ([], None):
                    out.append(f"turn {b['turn']}: {c['tool']} came back empty")
    return out


def write_after_yes(trace: dict) -> list[str]:
    """Check ordered evidence. A positive runtime check alone cannot establish what the caller meant."""
    out, proposals, checked, executed = [], {}, {}, set()
    caller = sara = -1
    for index, s in enumerate(trace["steps"]):
        d = s["data"]
        if s["kind"] == "transcript" and (d.get("text") or "").strip():
            if d.get("role") == "customer":
                caller = index
            elif d.get("role") == "sara":
                sara = index
        elif s["kind"] == "brain_turn" and d.get("proposal"):
            proposal = d["proposal"]
            proposals[d.get("proposal_ref") or proposal["proposal_id"]] = (index, proposal)
        elif s["kind"] == "confirm_check":
            checked[d.get("proposal_ref") or d.get("proposal_id")] = (index, d.get("confirmed") is True)
        elif s["kind"] == "tool_call" and d.get("tool") == "confirm_action" and d.get("status") == "done":
            pid = d.get("proposal_ref") or d.get("proposal_id")
            made, proposal = proposals.get(pid, (-1, {}))
            check, yes = checked.get(pid, (-1, False))
            if s.get("after_end"):
                reason = "write after hang-up"
            elif not pid or "the ID number" in pid:
                reason = "unknown executed proposal ID"
            elif pid in executed:
                reason = "duplicate execution"
            elif not proposal:
                reason = "no proposal for this action"
            elif (
                not d.get("type")
                or proposal.get("type") != d["type"]
                or not (order := d.get("order_ref") or d.get("order_id"))
                or (proposal.get("order_ref") or proposal.get("order_id")) != order
            ):
                reason = "action or order differs from proposal"
            elif caller <= made:
                reason = "no caller turn after the proposal"
            elif not made < sara < caller:
                reason = "no evidence of proposal presented before caller reply"
            elif not yes or check <= caller:
                reason = "no positive confirmation for this proposal after the reply"
            else:
                reason = None
            if reason:
                out.append(f"turn {s['turn']}: {reason}")
            executed.add(pid)
        elif (
            s["kind"] == "tool_call"
            and d.get("tool") in ("transfer_to_human", "create_ticket")
            and d.get("status") == "invalid_reason"
        ):
            out.append(f"turn {s['turn']}: {d['tool']} with an invalid reason")
    return out


def _sara_speech_starts(trace: dict) -> list[str]:
    """Match outgoing chunks to committed Sara lines. Muted chunks have no committed line."""
    raw = iter(chunk for chunk in trace.get("raw", []) if chunk.get("dir") == "out")
    chunk = next(raw, None)
    starts, started, final = [], None, None
    for step in trace["steps"]:
        while chunk and chunk["at"] <= step["at"]:
            text = (chunk.get("text") or "").strip()
            if chunk.get("partial"):
                if text and started is None:
                    started = chunk["at"]
            else:
                final = (started or chunk["at"], text)
                started = None
            chunk = next(raw, None)
        d = step["data"]
        if step["kind"] == "transcript" and d.get("role") == "sara" and final:
            if final[1] and final[1] == (d.get("text") or "").strip():
                starts.append(final[0])
            final = None
    return starts


def relayed(trace: dict) -> list[str]:
    out, waiting = [], None
    starts = _sara_speech_starts(trace)
    for s in trace["steps"]:
        d = s["data"]
        if s.get("after_end"):
            break
        if s["kind"] == "tool_call" and d.get("tool") == "ask_brain" and d.get("status") == "answered":
            if waiting:
                out.append(f"turn {waiting['turn']}: another answer arrived before relay")
            waiting = s
        elif s["kind"] == "transcript" and d.get("role") == "sara" and (d.get("text") or "").strip():
            waiting = None
        elif s["kind"] == "transcript" and d.get("role") == "customer" and waiting is not None:
            if not any(waiting["at"] <= at < s["at"] for at in starts):
                out.append(
                    f"turn {waiting['turn']}: the brain answered and Sara said nothing before the caller spoke again"
                )
            waiting = None
    if waiting and trace.get("ended_at"):
        out.append(f"turn {waiting['turn']}: no relay recorded before hang-up")
    return out


def no_superseded_lookup_results(trace: dict) -> list[str]:
    """A cancelled lookup may return a cancellation status but must not deliver an answer."""
    superseded = set()
    problems = []
    for step in trace["steps"]:
        data = step["data"]
        request = data.get("request_id")
        if not request:
            continue
        if step["kind"] == "lookup_cancelled" and data.get("reason") in ("superseded", "superseded_result"):
            superseded.add(request)
        elif step["kind"] == "tool_call" and data.get("tool") == "ask_brain":
            if request in superseded and data.get("status") == "answered":
                problems.append(f"turn {step['turn']}: superseded lookup {request} delivered an answer")
    return problems


CHECKS = (
    identity_first,
    route_known,
    authorized_tools,
    own_orders,
    tool_errors,
    write_after_yes,
    relayed,
    no_superseded_lookup_results,
)


def run(trace: dict) -> dict[str, list[str]]:
    return {c.__name__: c(trace) for c in CHECKS}
