"""One trace per call: the call log JSONL *is* the trace. Every runner (a real
call, the brain-text runner, the Live-typed and Live-audio harnesses) writes it through the same `Observer`, so a
synthetic trace and a real one have the same events. `load_trace` joins them for the review page.

Pipeline states (§3), tagged on each step by `state_of`; a failure is blamed on the first state that broke:
- `Hear`: the caller's transcript (and Live's raw input chunks); `Speak`: Sara's audio vs her text;
- `Delegate`: `ask_brain`; `Route`: the supervisor's tool calls (and an injection report);
- `Exec`: a shop tool (its tool choice and arguments are judged as `Select` / `Args` on the same step);
- `Retrieve`: FAQ/product search; `Answer`: the brain's answer (and the refund reviewer); `Gate`: the output gate;
- `Relay`: what Sara said, and the monitor's flags on it; `Act`: Sara's own tools (identity, confirm, ticket).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

STATES = ("Hear", "Delegate", "Route", "Select", "Args", "Exec", "Retrieve", "Answer", "Gate", "Relay",
          "Speak", "Act")  # fmt: skip
RUNNERS = ("real", "brain-text", "live-typed", "live-audio")
CALLER_TYPES = ("person", "script", "simulator", "branching")
SEARCH_TOOLS = {"search_faq": "faq_id", "search_products": "product_id", "search_docs": "source"}
# kinds the browser's brain panel does not need (the trace only)
TRACE_ONLY = {"lookup_started", "lookup_attempt", "lookup_cancelled", "lookup_finished", "case_file",
              "transcript", "live_transcript", "live_served", "sara_turn", "brain_turn", "call_started",
              "call_ended", "greeting_sent", "greeting_interrupted", "caller_audio_started", "reply_audio_sent", "lookup_progress_sent", "audio_saved", "caller_verdict", "monitor_score"}  # fmt: skip


def digest(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:12]


def brain_version(brain: Any) -> str:
    """The brain program's hash: every predictor's instructions, fields and demos (what optimizers change)."""
    program = getattr(brain, "primary", brain)  # FallbackBrain wraps the ShopBrain
    if not hasattr(program, "named_predictors"):
        return type(program).__name__.lower()  # a fixture brain (L2/L3 harness)
    state = [
        [
            name,
            p.signature.instructions,
            {k: (f.json_schema_extra or {}).get("desc") for k, f in p.signature.fields.items()},
            [dict(d) for d in p.demos],
        ]
        for name, p in program.named_predictors()
    ]  # fmt: skip  (the LM is not part of the program: its id is logged on its own)
    return digest(json.dumps(state, sort_keys=True, default=str))


@lru_cache(maxsize=1)
def source_version() -> str:
    """Fingerprint the running tree once per process, including uncommitted backend changes."""
    root = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        h.update(str(path.relative_to(root)).encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def versions(limits: Any, *, sara: str | None, brain: str | None, models: dict) -> dict:
    return {
        "sara": sara,
        "brain": brain,
        "backend": source_version(),
        "limits": digest(repr(limits)),
        **models,
    }


def version_id(parts: dict | None) -> str | None:
    """One fingerprint for the Sara who answered: what she and the brain are told, the models and the limits.
    The code is left out: every edit would be a new version with too few calls to judge."""
    if not parts:
        return None
    return digest(json.dumps({k: v for k, v in parts.items() if k != "backend"}, sort_keys=True))


def call_started(tools: Any, *, runner: str, caller_type: str, models: dict, sara: str | None,
                 brain: str | None, **extra: Any) -> None:  # fmt: skip
    """The trace's header (12.2, 12.3): who, how, and the versions of everything that answered."""
    assert runner in RUNNERS and caller_type in CALLER_TYPES, (runner, caller_type)
    tools._emit("call_started", {"runner": runner, "caller_type": caller_type,
                                 "schema": 2, "shop_date": str(tools.state.today),
                                 "versions": versions(tools.limits, sara=sara, brain=brain, models=models),
                                 **extra})  # fmt: skip


def call_ended(tools: Any) -> None:
    s = tools.state
    tools._emit("call_ended", {"outcome": s.outcome, "language": s.language, "customer_id": s.customer_id,
                               "ticket_id": s.ticket_id, "brain_llm_calls": s.counters.brain_llm_calls})  # fmt: skip


def retrieved(tool: str, output: str) -> list[dict]:
    """FAQ/product ids or help-center documents a search returned, best first (rank 1)."""
    if tool not in SEARCH_TOOLS:
        return []
    try:
        data = json.loads(output)
    except (TypeError, ValueError):
        return []
    rows = (
        (data.get("results") or data.get("products") or data.get("passages") or [])
        if isinstance(data, dict)
        else data
    )
    key = SEARCH_TOOLS[tool]
    return [{"id": r[key], "rank": i} for i, r in enumerate(rows, 1) if isinstance(r, dict) and key in r]


def state_of(event: dict) -> str | None:
    kind, data = event["kind"], event.get("data", {})
    match kind:
        case "transcript":
            return "Hear" if data.get("role") == "customer" else "Relay"
        case "live_transcript":
            return "Hear" if data.get("dir") == "in" else "Speak"
        case "sara_turn" | "audio_saved":
            return "Speak"
        case (
            "lookup_started"
            | "lookup_attempt"
            | "lookup_cancelled"
            | "ask_brain_progress"
            | "waiting_line"
            | "must_say"
        ):
            return "Delegate"
        case "case_file":
            return "Retrieve"
        case "tool_call":
            return "Delegate" if data.get("tool") == "ask_brain" else "Act"
        case "transcript_flag":
            return {"repeated_input": "Hear", "speech_without_text": "Speak"}.get(data.get("kind"), "Relay")
        case "gate_flag":
            return "Gate"
        case "injection":
            return "Route"
        case "handoff":
            return "Act"
        case "brain_step":
            return {"supervisor": "Route", "refund_reviewer": "Answer"}.get(data.get("step"), "Select")
    return None


def _brain_steps(turn: dict) -> list[dict]:
    """A brain turn, split into its states: route, each shop call, the answer, the gate."""
    steps = [{"state": "Route", "what": "route", "calls": turn.get("route", [])}]
    for c in turn.get("shop_calls", []):
        steps.append({"state": "Retrieve" if c["tool"] in SEARCH_TOOLS else "Exec", "what": "shop_call", **c})
    steps.append({"state": "Answer", "what": "answer", "answer": turn.get("answer")})
    steps.append({"state": "Gate", "what": "gate", "flags": turn.get("gate_flags", [])})
    return steps


def load_trace(path: Path) -> dict:
    """The call's events joined into one record: header, numbered turns, every step with its state and turn,
    and the totals (latency, tokens, $)."""
    events = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    first = {e["kind"]: e for e in reversed(events)}  # the first event of each kind
    started, ended = first.get("call_started"), first.get("call_ended")
    turn, turns, steps, brain_turns, monitoring = 0, [], [], [], {}
    after_end = False
    for line, e in enumerate(events, 1):
        kind, data = e["kind"], e.get("data", {})
        if kind == "call_ended":
            after_end = True
        if kind == "monitor_score":
            for name, result in data["scores"].items():
                why = [
                    n.removeprefix(f"{name}: ") for n in data.get("evidence", []) if n.startswith(f"{name}: ")
                ]
                monitoring[name] = {**result, "at": e["at"], "why": why}
            continue
        if kind == "transcript":
            if data.get("role") == "customer":
                turn += 1
            turns.append({"turn": turn, "role": data.get("role"), "text": data.get("text"), "at": e["at"],
                          "repeated": bool(data.get("repeated"))})  # fmt: skip
        if kind in ("live_transcript", "call_started", "call_ended", "caller_verdict"):
            continue  # raw chunks stay in `raw`; the header and verdict are fields of their own
        event_turn = data.get("origin_turn", turn)
        if kind == "brain_turn":
            brain_turns.append(
                {
                    "turn": event_turn,
                    "line": line,
                    "after_end": after_end,
                    **data,
                    "graph_steps": data.get("steps") or [],
                    "steps": _brain_steps(data),
                }
            )
        steps.append(
            {
                "turn": event_turn,
                "line": line,
                "after_end": after_end,
                "state": state_of(e),
                "kind": kind,
                "at": e["at"],
                "data": data,
            }
        )
    lm = [c for b in brain_turns for c in b.get("lm", [])]
    verdicts = [e for e in events if e["kind"] == "caller_verdict"]
    return {
        "call_id": events[0]["call_id"] if events else Path(path).stem,
        "header": (started or {}).get("data", {}),
        "started_at": events[0]["at"] if events else None,
        "duration_s": _seconds(events[0]["at"], (ended or events[-1])["at"]) if events else 0.0,
        "ended_at": ended["at"] if ended else None,
        **{k: (started or {}).get("data", {}).get(k) for k in ("runner", "caller_type", "versions")},
        "version": version_id((started or {}).get("data", {}).get("versions")),
        "customer": (started or {}).get("data", {}).get("customer"),
        "ended": (ended or {}).get("data"),
        "monitoring": monitoring,
        "turns": turns,
        "steps": steps,
        "brain_turns": brain_turns,
        "raw": [e["data"] | {"at": e["at"]} for e in events if e["kind"] == "live_transcript"],
        "audio": (first.get("audio_saved") or {}).get("data"),
        "verdict": verdicts[-1]["data"] if verdicts else None,
        "flags": [
            s["data"] | {"kind": s["kind"], "reason": s["data"].get("kind"), "turn": s["turn"]}
            for s in steps
            if s["kind"] in ("gate_flag", "transcript_flag", "injection")
        ],  # fmt: skip
        "totals": {
            "lm_calls": len(lm),
            "tokens": sum(c.get("tokens") or 0 for c in lm),
            "cost_usd": round(sum(c.get("cost") or 0 for c in lm), 6),
            "brain_ms": [b.get("ms") for b in brain_turns],
            "served_models": sorted(
                {c["served"] for c in lm if c.get("served")}
                | {s["data"]["model_version"] for s in steps if s["kind"] == "live_served"}
            ),
        },  # fmt: skip
    }


def _seconds(a: str, b: str) -> float:
    return round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds(), 1)
