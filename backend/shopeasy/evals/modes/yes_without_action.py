"""`yes_without_action` (code, evals/rubrics/yes_without_action.md): the caller's yes reaches no prepared action."""

from __future__ import annotations

from shopeasy.evals.modes.common import timeline


def check(trace: dict) -> list[str]:
    return [f"turn {e['turn']}: confirm_action → unknown_proposal" for e in timeline(trace)
            if e["who"] == "tool" and e["data"].get("tool") == "confirm_action"
            and e["data"].get("status") == "unknown_proposal"]  # fmt: skip
