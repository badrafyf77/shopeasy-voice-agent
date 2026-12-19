"""Flag an automatic technical handoff before retrying a failed lookup."""

from __future__ import annotations


def check(trace: dict) -> list[str]:
    retried: set[int] = set()
    failures: set[int] = set()
    automatic_tickets: set[int] = set()
    for step in trace["steps"]:
        if step.get("after_end") or step["kind"] == "call_ended":
            break
        kind, data, turn = step["kind"], step["data"], step["turn"]
        if kind == "lookup_attempt" and data.get("attempt", 1) > 1:
            retried.add(turn)
        elif kind == "tool_call" and data.get("tool") == "ask_brain":
            status = data.get("status")
            if status == "retrying":
                retried.add(turn)
            elif status in {"timeout", "failed", "technical_problem", "provider_unavailable"}:
                failures.add(turn)
                if data.get("ticket_id"):
                    automatic_tickets.add(turn)
        elif kind == "handoff" and data.get("reason") == "technical_failure":
            automatic_tickets.add(turn)
    return [
        f"turn {turn}: opened a technical-failure ticket without retrying"
        for turn in sorted((failures & automatic_tickets) - retried)
    ]
