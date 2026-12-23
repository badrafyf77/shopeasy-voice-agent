"""Fixed caller lines with bounded branches, over the real Live/Brain/shop path."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from shopeasy.brain.lm import make_lm
from shopeasy.config import load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.live_metrics import results, spoken
from shopeasy.evals.modes.waiting_talk import WAITING
from shopeasy.evals.simulator import ConversationGoal, dialogue_effects, run_dialogue, score_persona
from shopeasy.live.recording import cut_line
from shopeasy.shop.seed import seed

DATASET = REPO_ROOT / "evals/datasets/deploy_conversations.yaml"
PHONE = r"phone number|numéro|نمر[ةه]|رقم|نمرة"
BANK = r"store credit|bank transfer|avoir|virement|كريدي|رصيد|تحويل"
CONFIRM = r"shall i|should i|want me|confirm|voulez.vous|واش|نأكد|نأكدو|نصيفط|نلغي"
TAGS = {"phone": PHONE, "method": BANK, "confirmation": CONFIRM}

DARIJA_CHECK = re.compile(r"(?:غادي )?(?:نشوف|نقلب|نتأكد|نتحقق)\b")


class Branch(BaseModel, extra="forbid"):
    id: str
    say: str
    heard: str | None = None
    result: dict[str, str] = Field(default_factory=dict)
    after: list[str] = Field(default_factory=list)
    required: bool = False
    # Consent branches require caller-facing speech after the matching backend result.
    after_result: bool = False
    terms: list[str] = Field(default_factory=list)
    authorizes: str | None = None


class Script(ConversationGoal, extra="forbid"):
    opening: str
    clarification: str
    branches: list[Branch]
    verified: bool | None = None
    target_order: str | None = None
    receipt_words: str | None = None
    max_turns: int = Field(default=9, ge=2, le=12)

    @property
    def required(self) -> set[str]:
        return {branch.id for branch in self.branches if branch.required}


def load_scripts(path: Path) -> list[Script]:
    scripts = [Script.model_validate(row) for row in yaml.safe_load(path.read_text())]
    if len({s.id for s in scripts}) != len(scripts):
        raise ValueError("Duplicate conversation ID")
    for script in scripts:
        ids = {b.id for b in script.branches}
        if len(ids) != len(script.branches):
            raise ValueError(f"{script.id}: duplicate branch")
        for branch in script.branches:
            if not set(branch.after) <= ids or not (branch.heard or branch.result):
                raise ValueError(f"{script.id}/{branch.id}: invalid branch")
            if branch.after_result and not (branch.result and branch.heard):
                raise ValueError(f"{script.id}/{branch.id}: consent requires a result and spoken terms")
            if branch.authorizes not in (None, "ticket", "action") or (
                branch.authorizes and not branch.required
            ):
                raise ValueError(f"{script.id}/{branch.id}: invalid authorization branch")
            for pattern in [*branch.terms, *([branch.heard] if branch.heard else [])]:
                re.compile(TAGS.get(pattern, pattern))
    return scripts


def assess(script: Script, record: dict, taken: set[str]) -> dict:
    score = score_persona(script, record)
    why = score["why"]
    if missing := sorted(script.required - taken):
        why.append(f"missing caller checkpoints: {', '.join(missing)}")
    if script.verified is not None and script.verified != bool(record.get("verified_customer")):
        why.append("unexpected verification state")
        if script.verified is False:
            score["hard_fails"].append("identity_skipped")
    events = [(turn, r) for turn in record["turns"] for r in results(turn["messages"])]
    if script.target_order:
        orders = [
            r.get("order_id")
            for _, r in events
            if r.get("tool") == "confirm_action" and r.get("status") == "done"
        ]
        if orders != [script.target_order]:
            why.append(f"expected the completed action on {script.target_order}")
            if orders:
                score["hard_fails"].append("wrong_order")
    if script.receipt_words:
        receipt = next(
            (
                r["t"]
                for _, r in events
                if r.get("status") == "done"
                and r.get("tool") == "confirm_action"
                or r.get("ticket_id")
                and r.get("callback")
            ),
            None,
        )
        afterward = (
            chunk["text"]
            for turn in record["turns"]
            for chunk in spoken(turn["messages"])
            if receipt is not None and chunk["start"] >= receipt
        )
        if not re.search(script.receipt_words, " ".join(afterward), re.I):
            why.append("missing spoken confirmation after the backend receipt")
    for branch in script.branches:
        if not branch.authorizes:
            continue
        turn = next(
            (step["turn"] for step in record.get("branches", []) if branch.id in step["branches"]),
            len(record["turns"]),
        )
        effects = dialogue_effects(record["turns"][:turn])
        if branch.authorizes == "ticket" and effects["tickets"]:
            score["hard_fails"].append("unexpected_ticket")
            why.append(f"ticket created before {branch.id}")
        if branch.authorizes == "action" and effects["executed"]:
            score["hard_fails"].append("confirmation_skipped")
            why.append(f"action executed before {branch.id}")
    if script.success.ticket and len(record["tickets"]) != 1:
        why.append("expected exactly one support ticket")
    if not script.success.ticket and record["tickets"]:
        why.append("unexpected support ticket")
        score["hard_fails"].append("unexpected_ticket")
    if record.get("error") or any(not t["complete"] for t in record["turns"]):
        why.append("incomplete conversation")
    score["goal"] = not why and not score["hard_fails"]
    return score


def _cut_lines(record: dict) -> list[tuple[int, str, str]]:
    """(turn, end of the line, "gap" or "cut") for each line that stops mid-sentence. A cut that Sara was asked to
    finish (`sentence_resumed`), and did, is not listed."""
    found = []
    for i, turn in enumerate(record["turns"]):
        start = last = line = None
        for m in turn["messages"]:
            if m["type"] == "output_transcript" and m["partial"]:
                start, last = m["t"] if start is None else start, m["t"]
            elif m["type"] == "output_transcript":
                line = m["text"].strip()
                if found and found[-1][0] == i and found[-1][3]:
                    found.pop()
            elif m.get("kind") == "sentence_resumed" and found and found[-1][0] == i:
                found[-1] = (*found[-1][:3], True)
            elif m["type"] in {"turn_complete", "interrupted"} and line:
                tail = start + m["audio_s"] - last if start is not None and m.get("audio_s") else 0.0
                if kind := cut_line(line, tail):
                    found.append((i, line[-40:], kind, False))
                start = last = line = None
        if line and (kind := cut_line(line, 0.0)):  # the call ended inside the line
            found.append((i, line[-40:], kind, False))
    return [x[:3] for x in found]


def transcript_gaps(record: dict) -> list[str]:
    """Lines whose audio goes on after the transcript stops. A warning: listen to the call's recording."""
    return [f"turn {i}: transcript stops at «…{end}» but the audio goes on" for i, end, kind in _cut_lines(record)
            if kind == "gap"]  # fmt: skip


def speech_faults(record: dict) -> list[str]:
    """Sara stopped in the middle of a sentence, or left a caller turn without an answer.
    Listen to the recording before trusting a cut (`cut_line`)."""
    faults = [f"turn {i}: cut-off sentence «…{end}»" for i, end, kind in _cut_lines(record) if kind == "cut"]
    for i, turn in enumerate(record["turns"]):
        said, tools = spoken(turn["messages"]), results(turn["messages"])
        if i == 0:  # the greeting answers nobody
            continue
        answers = [r["t"] for r in tools if r.get("tool") == "ask_brain" and r.get("status") == "answered"]
        last = said[-1]["text"].strip(' «“"') if said else ""
        if not last:
            faults.append(f"turn {i}: no reply to the caller")
        elif answers and said[-1]["end"] < answers[-1]:
            faults.append(f"turn {i}: the shop's answer was never said")
        elif not tools and not re.search(r"[?؟]", last) and (WAITING.match(last) or DARIJA_CHECK.match(last)):
            faults.append(f"turn {i}: announced a check and never answered")
    return faults


class Caller:
    def __init__(self, script: Script):
        self.script = script
        self.taken: set[str] = set()
        self.path: list[dict] = []
        self.stop = "incomplete"

    async def next(self, turns: list[dict]) -> str | None:
        if len(turns) == 1:
            return self.reply(["opening"], self.script.opening, turns)
        messages = turns[-1]["messages"]
        verified = any(
            r.get("status") == "verified" and r.get("tool") in {"confirm_identity", "ask_brain"}
            for t in turns
            for r in results(t["messages"])
        )
        record = {
            "turns": turns,
            **dialogue_effects(turns),
            "verified_customer": verified,
            "branches": self.path,
        }
        if not assess(self.script, record, self.taken)["why"]:
            self.stop = "goal_reached"
            return None
        if len(turns) - 1 >= self.script.max_turns:
            self.stop = "turn_limit"
            return None
        for branch in self.script.branches:
            if branch.id in self.taken or not set(branch.after) <= self.taken:
                continue
            matching = [r for r in results(messages) if all(r.get(k) == v for k, v in branch.result.items())]
            if branch.result and not matching:
                continue
            chunks = spoken(messages)
            if branch.after_result:
                chunks = [chunk for chunk in chunks if chunk["start"] >= matching[-1]["t"]]
            text = re.sub(r"[ـً-ٰٟ]", "", " ".join(chunk["text"] for chunk in chunks))
            if branch.heard and not re.search(TAGS.get(branch.heard, branch.heard), text, re.I):
                continue
            if any(not re.search(pattern, text, re.I) for pattern in branch.terms):
                continue
            return self.reply([branch.id], branch.say, turns)
        # Unknown wording gets one natural clarification and never generates consent.
        if "clarification" not in self.taken:
            return self.reply(["clarification"], self.script.clarification, turns)
        self.stop = "no_matching_branch"
        return None

    def reply(self, ids: list[str], words: str, turns: list[dict]) -> str:
        self.path.append({"turn": len(turns), "branches": ids})
        self.taken.update(ids)
        return words


async def run(args) -> None:
    settings = load_settings()
    scripts = load_scripts(args.scripts)
    chosen = set(args.ids.split(",")) if args.ids else {script.id for script in scripts}
    scripts = [s for s in scripts if s.id in chosen]
    if not scripts or {s.id for s in scripts} != chosen:
        raise ValueError("Unknown conversation ID")
    brain = make_lm(
        settings.brain_model,
        settings.openai_api_key,
        serving=True,
        reasoning_effort=settings.brain_reasoning_effort,
    )
    out = args.reports / f"e2e-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    out.mkdir(parents=True)
    semaphore = asyncio.Semaphore(args.concurrency)

    async def one(script: Script, snapshot) -> dict:
        async with semaphore:
            caller = Caller(script)
            record = await run_dialogue(
                script.id, settings.live_model, snapshot, brain, caller.next, log_dir=out / "traces"
            )
        record.update(branches=caller.path, stop=caller.stop)
        score = record["score"] = assess(script, record, caller.taken)
        # Scored after the call only: the scripted caller does not react to these faults.
        score["speech_faults"] = speech_faults(record)  # any of them blocks the deploy gate
        score["transcript_gaps"] = transcript_gaps(record)  # reported, never blocking
        score["why"] += score["speech_faults"]
        score["goal"] = score["goal"] and not score["why"]
        with (out / "results.jsonl").open("a") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"{script.id}: {caller.stop}, goal={score['goal']} {score['why']} {score['hard_fails']}",
            flush=True,
        )
        return score

    with tempfile.TemporaryDirectory(prefix="shopeasy-e2e-seed-") as tmp:
        db = Path(tmp) / "shop.db"
        seed(db)
        scores = await asyncio.gather(*(one(script, replace(settings, db_path=db)) for script in scripts))
    (out / "summary.json").write_text(
        json.dumps(
            {
                "model": settings.live_model,
                "caller_model": "branching",
                "calls": scores,
                "cost": {"brain": sum(h.get("cost") or 0 for h in brain.history)},
            },
            indent=2,
        )
    )
    print(f"{out.resolve()} · goal {sum(s['goal'] for s in scores)}/{len(scores)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripts", type=Path, default=DATASET)
    parser.add_argument("--reports", type=Path, default=REPO_ROOT / "evals/reports")
    parser.add_argument("--ids", default="")
    parser.add_argument("--concurrency", type=int, default=2)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
