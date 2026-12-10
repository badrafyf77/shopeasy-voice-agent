"""`gives_up_early` (code, evals/rubrics/gives_up_early.md): a ticket at the first brain failure, with no retry."""

from __future__ import annotations

from shopeasy.evals.modes.common import timeline


def check(trace: dict) -> list[str]:
    out, retried = [], set()
    for e in timeline(trace):
        if e["who"] == "tool" and e["data"].get("tool") == "ask_brain":
            status = e["data"].get("status")
            if status == "retrying":
                retried.add(e["turn"])
            elif status in ("timeout", "failed", "technical_problem") and e["turn"] not in retried:
                out.append(f"turn {e['turn']}: ask_brain {status} with no retry")
    return out
