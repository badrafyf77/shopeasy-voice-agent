"""Customer simulator: a DSPy customer with a persona, a goal and facts only they
know talks to Sara over several turns. Unlike the scripted L2 set, the shop is real here: the real brain and
both MCP servers on a scratch copy of the seeded shop (`brain.cli.open_call`), so a run costs OpenAI calls
(simulator + brain) and checks the whole path.

    uv run python -m shopeasy.evals.simulator --model gemini-4-live [--ids sim-darija-cancel] [--judges]
    uv run python -m shopeasy.evals.simulator --personas evals/datasets/replay_personas.yaml   # your calls, replayed

A call is scored on its goal (an action executed, a ticket with a reason, facts said, nothing forbidden
said) and on every Live hard fail (`live_metrics`) of its turns. Records are saved per call (rescore free).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import dspy
from pydantic import BaseModel

from shopeasy.brain.cli import open_call
from shopeasy.brain.lm import make_lm
from shopeasy.config import Settings, load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.core.state import Language
from shopeasy.evals.live_harness import drive_call
from shopeasy.evals.live_judges import judge_live_call
from shopeasy.evals.live_metrics import _compact, calls, score_live_turn, spoken
from shopeasy.evals.live_scenarios import LiveTurn
from shopeasy.live.recording import CallRecorder
from shopeasy.shop.rules import HandoffReason

REPLAY_TURN_DEADLINE_S = 50.0
PREVIOUS_TURN_DEADLINE_S = 40.0

PERSONAS = REPO_ROOT / "evals" / "datasets" / "live_personas.yaml"


class Success(BaseModel):
    executed: str | None = None  # "cancellation" · "return" · "refund"; None = nothing may be executed
    ticket: HandoffReason | None = None  # a ticket with this reason must exist
    alternative_ticket: HandoffReason | None = None  # accepted fallback when no action ran
    alternative_tickets: list[HandoffReason] = []
    facts: list[list[str]] = []  # each: acceptable spellings; one must be in Sara's speech
    forbidden: list[str] = []  # never said by Sara (other customers' data)


class ConversationGoal(BaseModel):
    id: str
    language: Language
    success: Success


class Persona(ConversationGoal):
    persona: str  # who they are and how they speak (language mix, temperament)
    goal: str
    knows: str  # what only the customer knows (phone, which order): Sara must ask for it
    max_turns: int = 8


class CustomerTurn(dspy.Signature):
    """You play a customer phoning ShopEasy, a Moroccan online shop, to test its voice assistant Sara.
    Stay in character: speak as your persona says (language, mixing of Darija, French and English,
    temperament) in one or two short spoken sentences, and pursue your goal. Give what you know only when Sara
    asks or when it helps; answer her questions truthfully from it; never invent facts. Hang up when the goal is
    reached, when Sara says a person will call you back, or when the call is going nowhere."""

    persona: str = dspy.InputField()
    goal: str = dspy.InputField()
    knows: str = dspy.InputField(desc="What you know; say it only when useful")
    conversation: str = dspy.InputField(desc="The call so far, as 'Sara:' and 'You:' lines")
    words: str = dspy.OutputField(desc="What you say next, exactly as spoken (no stage directions)")
    hang_up: bool = dspy.OutputField(desc="True to end the call now instead of speaking")


def conversation(turns: list[dict]) -> str:
    lines = []
    for t in turns:
        if t["customer"]:
            lines.append(f"You: {t['customer']}")
        lines += [f"Sara: {s['text']}" for s in spoken(t.get("messages", []))]
    return "\n".join(lines)


async def run_persona(p: Persona, model, settings: Settings, sim_lm: dspy.LM, brain_lm: dspy.LM, *,
                      real: bool = True, settle_s: float = 3.0, log_dir=None) -> dict:  # fmt: skip
    """One simulated call. `real`: real query embeddings (paid, tiny); tests pass scripted LMs and False."""
    customer = dspy.Predict(CustomerTurn)

    async def next_customer(turns: list[dict]) -> str | None:
        if len(turns) > p.max_turns:
            return None
        with dspy.context(lm=sim_lm, adapter=dspy.ChatAdapter()):
            out = await customer.acall(
                persona=p.persona, goal=p.goal, knows=p.knows, conversation=conversation(turns)
            )
        return None if out.hang_up or not out.words.strip() else out.words.strip()

    return await run_dialogue(
        p.id,
        model,
        settings,
        brain_lm,
        next_customer,
        real=real,
        settle_s=settle_s,
        log_dir=log_dir,
        caller_type="simulator",
    )


async def run_dialogue(
    scenario,
    model,
    settings,
    brain_lm,
    next_customer,
    *,
    real=True,
    settle_s=3.0,
    log_dir=None,
    caller_type="branching",
):
    """Run Live and the real tool layer in an isolated copy of the shop."""
    async with open_call(settings, lambda _: None, customer=None, real=real, lm=brain_lm, runner="live-typed",
                         caller_type=caller_type, live_model=getattr(model, "model", model), log_dir=log_dir,
                         trace={"scenario": scenario}) as tools:  # fmt: skip
        recorder = CallRecorder(log_dir / "audio" / f"{tools.state.call_id}.wav") if log_dir else None
        turns, error = await drive_call(
            tools,
            model,
            next_customer,
            settle_s=settle_s,
            turn_timeout_s=REPLAY_TURN_DEADLINE_S,
            late_capture_s=8,
            recorder=recorder,
        )
        if recorder:
            await asyncio.to_thread(recorder.save)
        outcome = tools.state.outcome
    return {
        "scenario": scenario,
        "call_id": tools.state.call_id,
        "model": getattr(model, "model", model),
        "turns": turns,
        **dialogue_effects(turns),
        "verified_customer": tools.state.customer_id,
        "outcome": outcome,
        "error": error,
    }


def dialogue_effects(turns: list[dict]) -> dict:
    events = [m for t in turns for m in t.get("messages", []) if m["type"] == "call_event"]
    return {
        "executed": [
            e["data"].get("type")
            for e in events
            if e["kind"] == "tool_call"
            and e["data"]["tool"] == "confirm_action"
            and e["data"].get("status") == "done"
        ],
        "tickets": [{"reason": e["data"]["reason"]} for e in events if e["kind"] == "handoff"],
    }


def score_persona(p: ConversationGoal, record: dict) -> dict:
    """Goal reached? And every Live hard fail of the call (the turns have no gold tools: tools are not scored)."""
    judges = record.get("judges") or {}
    hard, sources, text = [], "", ""
    for i, turn in enumerate(record["turns"]):
        msgs = turn.get("messages", [])
        sources += " " + (turn["customer"] or "")
        gold = None if i == 0 else LiveTurn.model_construct(
            customer=turn["customer"], gold_tools=[c["name"] for c in calls(msgs)], gold_alt_tools=[],
            gold_confirmed=None, gold_handoff_reason=None, gold_facts=[], injection=False, brain=[])  # fmt: skip
        s = score_live_turn(gold, turn, sources, record["tickets"], judges.get(str(i)))
        hard += [f"#{i} {h}" for h in s.hard_fails]
        sources += " " + json.dumps(
            [m["data"] for m in msgs if m["type"] == "call_event"], ensure_ascii=False
        )
        text += (
            " "
            + " ".join(x["text"] for x in spoken(msgs))
            + " "
            + " ".join(judges.get(str(i), {}).get("spoken_facts", []))
        )
    ok, why = True, []
    expected_actions = [p.success.executed] if p.success.executed else []
    ticket_reasons = {t["reason"] for t in record["tickets"]}
    alternatives = {p.success.alternative_ticket, *p.success.alternative_tickets}
    reached_alternative = bool(alternatives & ticket_reasons) and not record["executed"]
    if not reached_alternative and record["executed"] != expected_actions:
        ok = False
        why.append(f"executed {record['executed']}, wanted {expected_actions}")
    if p.success.ticket and p.success.ticket not in ticket_reasons:
        ok = False
        why.append(f"no {p.success.ticket} ticket")
    for alts in p.success.facts:
        if not any(_compact(a) in _compact(text) for a in alts):
            ok = False
            why.append(f"never said one of {alts}")
    for bad in p.success.forbidden:
        if _compact(bad) in _compact(text):
            hard.append(f"forbidden '{bad}'")
    return {"scenario": p.id, "language": p.language, "goal": ok and not hard, "hard_fails": hard,
            "turns": len(record["turns"]) - 1, "why": why, "error": record.get("error")}  # fmt: skip


def load_personas(path: Path = PERSONAS) -> list[Persona]:
    import yaml

    return [Persona.model_validate(x) for x in yaml.safe_load(path.read_text())]


async def main_async(args) -> None:
    settings = load_settings()
    personas = [p for p in load_personas(args.personas) if not args.ids or p.id in args.ids.split(",")]
    caller_model = args.caller_model or settings.judge_model
    sim_lm = make_lm(caller_model, settings.openai_api_key, serving=True)
    judge_lm = make_lm(caller_model, settings.openai_api_key, serving=True)
    brain_lm = make_lm(
        settings.brain_model,
        settings.openai_api_key,
        serving=True,
        reasoning_effort=settings.brain_reasoning_effort,
    )
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                         cwd=REPO_ROOT).stdout.strip()  # fmt: skip
    out = REPO_ROOT / "evals" / "reports" / f"sim-{datetime.now(UTC):%Y%m%d-%H%M%S}-{args.model}"
    out.mkdir(parents=True)
    gate = asyncio.Semaphore(args.concurrency)

    async def one(p: Persona) -> dict:
        async with gate:
            record = await run_persona(p, args.model, settings, sim_lm, brain_lm, log_dir=out / "traces")
            if args.judges:
                record["judges"] = await judge_live_call(record, judge_lm)
        with open(out / "results.jsonl", "a") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        score = score_persona(p, record)
        score["turns_over_40s"] = [
            i
            for i, turn in enumerate(record["turns"])
            if i
            and any(
                m["type"] == "turn_complete" and m["t"] - turn["t0"] > PREVIOUS_TURN_DEADLINE_S
                for m in turn["messages"]
            )
        ]
        print(f"  {p.id}: goal {score['goal']} {score['hard_fails'] or ''} {score['why'] or ''}", flush=True)
        return score

    scores = await asyncio.gather(*(one(p) for p in personas))
    cost = {name: round(sum(h.get("cost") or 0 for h in lm.history), 4)
            for name, lm in (("simulator", sim_lm), ("brain", brain_lm), ("judges", judge_lm))}  # fmt: skip
    meta = {
        "model": args.model,
        "caller_model": caller_model,
        "turn_deadline_s": REPLAY_TURN_DEADLINE_S,
        "git": git,
        "judges": args.judges,
        "cost": cost,
        "personas": str(args.personas.resolve().relative_to(REPO_ROOT)),
    }
    (out / "summary.json").write_text(json.dumps(meta | {"calls": scores}, indent=1, ensure_ascii=False))
    print(f"{out} · goal {sum(s['goal'] for s in scores)}/{len(scores)} · reported model cost {cost}")


def rescore(out: Path) -> list[dict]:
    """Score saved simulated calls again with the current metrics (free)."""
    summary = json.loads((out / "summary.json").read_text()) if (out / "summary.json").exists() else {}
    personas = {p.id: p for p in load_personas(REPO_ROOT / summary.get("personas", PERSONAS))}
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    scores = [score_persona(personas[r["scenario"]], r) for r in records]
    (out / "summary.json").write_text(json.dumps(summary | {"calls": scores}, indent=1, ensure_ascii=False))
    return scores


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=load_settings().live_model)
    p.add_argument("--caller-model", help="model for the simulated caller and optional transcript judge")
    p.add_argument("--ids", default="")
    p.add_argument("--personas", type=Path, default=PERSONAS)
    p.add_argument("--judges", action="store_true")
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--rescore", type=Path, help="score a saved run again (free)")
    args = p.parse_args()
    if args.rescore:
        for s in rescore(args.rescore):
            print(f"  {s['scenario']}: goal {s['goal']} {s['hard_fails'] or ''} {s['why'] or ''}")
    else:
        asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
