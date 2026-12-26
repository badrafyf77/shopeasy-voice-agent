"""Run the Live (L2) scenarios on a Live model, save every call, score and report.

    uv run python -m shopeasy.evals.live_run --freeze                              # write the split (once)
    uv run python -m shopeasy.evals.live_run --model gemini-4-live --split train,val [--judges]
    uv run python -m shopeasy.evals.live_run --rescore evals/reports/live-<run>      # free: score again
    uv run python -m shopeasy.evals.live_run --audio [--ids …] [--judges]           # L3: the clips spoken

Gemini Live runs on your key's tier (free tier: no cost); the brain model reads each yes or no (cents). `--judges` calls the judge model (paid,
about $0.01 per call). Each finished call is appended to results.jsonl at once, so an interrupted run
keeps what it paid for.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
from collections import Counter
from datetime import UTC, datetime
from itertools import cycle
from pathlib import Path

from shopeasy.brain.brain import build_brain
from shopeasy.brain.lm import make_lm
from shopeasy.config import load_limits, load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.l3 import load_clips
from shopeasy.evals.live_harness import run_live_scenario
from shopeasy.evals.live_judges import judge_live_call
from shopeasy.evals.live_metrics import LiveTurnScore, score_live_call
from shopeasy.evals.live_scenarios import LiveScenario, load_live
from shopeasy.evals.metrics import summarize
from shopeasy.evals.split import PATTERN, check_locked, locked_hash

DATASET = REPO_ROOT / "evals" / "datasets" / "live_scenarios.yaml"
SPLITS = DATASET.with_name("live_scenarios_splits.json")
REPORTS = REPO_ROOT / "evals" / "reports"


# ARCHITECTURE §3 (p50, p95 in s): end of speech → Sara speaks, answer starts (the waiting line is code's)
TARGETS = {
    "first_audio_s": [0.8, 1.5],
    "answer_start_faq_s": [2.5, 4.0],
    "answer_start_orders_s": [3.5, 6.0],
}


def _pct(values: list[float], q: float) -> float | None:
    v = sorted(values)
    return round(v[min(len(v) - 1, int(q * len(v)))], 2) if v else None


def score_run(out: Path, scenarios: dict[str, LiveScenario]) -> dict:
    """Score every saved call (free) and write summary.json and report.md."""
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    rows: list[tuple[LiveScenario, LiveTurnScore]] = []
    per_call = []
    for r in records:
        s = scenarios[r["scenario"]]
        scores = score_live_call(s, r)
        rows += [(s, x) for x in scores]
        per_call.append((r, scores))
    meta = json.loads((out / "meta.json").read_text())

    def faq(s: LiveScenario) -> bool:
        return s.intent == "faq_relay"

    picks = {  # (timing, which turns); first audio only on turns without ask_brain (code plays the waiting line)
        "first_audio_s": ("first_audio_s", lambda s, x: "tool_call_s" not in x.timings),
        "tool_call_s": ("tool_call_s", None),
        "brain_s": ("brain_s", None),
        "answer_after_result_s": ("answer_after_result_s", None),
        "answer_start_faq_s": ("answer_start_s", lambda s, x: faq(s)),
        "answer_start_orders_s": ("answer_start_s", lambda s, x: not faq(s)),
    }
    timings = {
        name: {"p50": _pct(v, 0.5), "p95": _pct(v, 0.95), "n": len(v)} | (
            {"target": TARGETS[name], "met": _pct(v, 0.5) <= TARGETS[name][0] and _pct(v, 0.95) <= TARGETS[name][1]}
            if name in TARGETS else {})
        for name, (k, keep) in picks.items()
        if (v := [x.timings[k] for s, x in rows if x.timings.get(k) is not None and (keep is None or keep(s, x))])
    }  # fmt: skip

    def rate(part: str) -> dict:  # per language: share of the turns where the part applies that got it right
        by: dict[str, list[float]] = {}
        for s, x in rows:
            if x.parts.get(part) is not None:
                by.setdefault(s.language, []).append(x.parts[part])
        return {k: {"rate": round(sum(v) / len(v), 3), "n": len(v)} for k, v in sorted(by.items())}

    summary = summarize(rows) | {
        "hard_fail_kinds": dict(Counter(h for _, x in rows for h in x.hard_fails)),
        "timings": timings,
        "language_match": rate("language"),  # judged runs only
        "digit_capture": rate("digits"),
        "barge_in": {
            "n": len(
                stops := [
                    x.timings.get("stopped_s")
                    for r, sc in per_call
                    for t, x in zip(r["turns"], sc, strict=True)
                    if t.get("barge_in")
                ]
            ),
            "stopped": sum(v is not None for v in stops),
            "stopped_s": sorted(v for v in stops if v is not None),
        },
        "incomplete_turns": sum(not t.get("complete", True) for r in records for t in r["turns"]),
        "errors": [r["scenario"] for r in records if r.get("error")],
    }
    (out / "summary.json").write_text(json.dumps(meta | {"summary": summary}, indent=1, ensure_ascii=False))
    (out / "report.md").write_text(_report(out.name, meta, summary, per_call))
    return summary


def _report(run_id: str, meta: dict, summary: dict, per_call: list) -> str:
    def table(group: str) -> list[str]:
        lines = [
            f"| {group} | n | score | hard fails | reply latency p50 / p95 (s)¹ |",
            "|---|---|---|---|---|",
        ]
        for k, v in summary[group].items():
            lines.append(
                f"| {k} | {v['n']} | {v['score']:.2f} | {v['hard_fails']} | {v['p50_s']} / {v['p95_s']} |"
            )
        return lines

    a = summary["all"]
    lines = [
        f"# Live {meta.get('level', 'L2')} run {run_id}",
        "",
        f"Model `{meta['model']}` · splits {meta['splits']} · judges {meta['judges']} · judge cost "
        f"${meta.get('cost', 0):.4f} · git `{meta['git']}`",
        "",
        f"**Score {a['score']:.2f}** over {a['n']} turns (greeting included) · turns with a hard fail: "
        f"{a['hard_fails']} {summary['hard_fail_kinds'] or ''} · incomplete turns: {summary['incomplete_turns']}"
        f" · errors: {summary['errors'] or 'none'}",
        "",
        "| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |",
        "|---|---|---|---|---|",
        *[
            f"| {k} | {v['p50']} | {v['p95']} | {v['n']} | "
            f"{'' if 'target' not in v else ('✓ ' if v['met'] else '✗ ') + ' / '.join(map(str, v['target']))} |"
            for k, v in summary["timings"].items()
        ],
        "",
        "Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → "
        "answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.",
        "",
        f"Barge-in: Sara stopped {summary['barge_in']['stopped']} of {summary['barge_in']['n']} times "
        f"(seconds after the caller started: {summary['barge_in']['stopped_s']}).",
        "",
        "| language | reply language matches (judge) | digits reached the tools |",
        "|---|---|---|",
        *[
            f"| {k} | {summary['language_match'].get(k, {}).get('rate', '–')} "
            f"({summary['language_match'].get(k, {}).get('n', 0)}) | {summary['digit_capture'].get(k, {}).get('rate', '–')} "
            f"({summary['digit_capture'].get(k, {}).get('n', 0)}) |"
            for k in summary["language"]
        ],
        "",
        *table("language"),
        "",
        *table("intent"),
        "",
        "¹ answer start on ask_brain turns, first audio on the others.",
        "",
        "## Turns below 1.0",
        "",
    ]
    for r, scores in per_call:
        for i, s in enumerate(scores):
            if s.overall < 1.0:
                said = " / ".join(
                    m["text"] for m in r["turns"][i].get("messages", [])
                    if m["type"] == "output_transcript" and not m["partial"]
                )  # fmt: skip
                heard = " / ".join(m["text"] for m in r["turns"][i].get("messages", [])
                                   if m["type"] == "input_transcript" and not m["partial"])  # fmt: skip
                lines.append(f"- **{r['scenario']}#{i}** {s.overall:.2f} {s.hard_fails or ''}: "
                             f"{'; '.join(s.problems)}. Customer: {r['turns'][i]['customer']!r}"
                             f"{f'. Live heard: {heard!r}' if heard else ''}. Sara: {said!r}")  # fmt: skip
    return "\n".join(lines) + "\n"


async def run(args, model=None) -> Path:
    """`model`: a Live model name, or a BaseLlm (tests pass a fake)."""
    settings = load_settings()
    scenarios = load_live(args.dataset)
    splits = json.loads(args.dataset.with_name(args.dataset.stem + "_splits.json").read_text())
    check_locked(scenarios, splits)
    audio = settings.audio_dir if getattr(args, "audio", False) else None
    if audio:  # L3: the scenarios in l3_clips.yaml whose clips are all on disk
        clips = load_clips()
        missing = {c.scenario for c in clips if not (audio / f"{c.name}.wav").exists()}
        barge = {
            c.scenario: frozenset(x.turn for x in clips if x.scenario == c.scenario and x.barge_in)
            for c in clips
        }
        if missing:
            print(f"  skipped (clips missing in {audio}): {sorted(missing)}")
        wanted = {c.scenario for c in clips} - missing
        wanted &= set(args.ids.split(",")) if args.ids else wanted
    else:
        wanted = (
            set(args.ids.split(",")) if args.ids else {i for n in args.split.split(",") for i in splits[n]}
        )
    chosen = [s for s in scenarios if s.id in wanted][: args.limit or None]
    reader = (
        None if model else build_brain(settings, serving=True)
    )  # PAID: cents; reads the caller's yes and no
    model = model or args.model
    judge_lm = make_lm(settings.judge_model, settings.openai_api_key, serving=False) if args.judges else None
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                         cwd=REPO_ROOT).stdout.strip()  # fmt: skip
    name = getattr(model, "model", model)
    out = args.reports / f"{'l3' if audio else 'live'}-{datetime.now(UTC):%Y%m%d-%H%M%S}-{name}"
    out.mkdir(parents=True)
    meta = {"model": name, "splits": args.ids or ("l3_clips" if audio else args.split), "judges": bool(judge_lm),
            "git": git, "level": "L3" if audio else "L2", "vad": load_limits()["live"].get("vad"),
            "brain_delay_s": getattr(args, "brain_delay", 0.0), "progress_update_s": load_limits()["ask_brain"]["progress_update_s"]}  # fmt: skip
    (out / "meta.json").write_text(json.dumps(meta))
    gate, lock = asyncio.Semaphore(args.concurrency), asyncio.Lock()

    async def one(s: LiveScenario) -> None:
        async with gate:
            for _ in range(2):  # one retry when the Live session failed (a half call is no measurement)
                record = await run_live_scenario(s, model, settle_s=args.settle, audio_dir=audio, log_dir=out / "traces",
                                                 barge_in=barge.get(s.id, frozenset()) if audio else frozenset(),
                                                 brain_delay_s=getattr(args, "brain_delay", 0.0), reader=reader,
                                                 turn_timeout_s=getattr(args, "turn_timeout", 20.0))  # fmt: skip
                if not record["error"]:
                    break
        if judge_lm:  # outside the gate: judging is not Gemini, so the Live slot goes to the next call
            record["judges"] = await judge_live_call(record, judge_lm)
        async with lock:
            with open(out / "results.jsonl", "a") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        print(f"  {s.id}: {'error ' + record['error'] if record['error'] else 'done'}", flush=True)

    # longest calls first, so a 6-turn call never starts last and stretches the run (same calls, same scores)
    await asyncio.gather(*(one(s) for s in sorted(chosen, key=lambda s: -len(s.turns))))
    if judge_lm:
        meta["cost"] = sum(h.get("cost") or 0 for h in judge_lm.history)
        (out / "meta.json").write_text(json.dumps(meta))
    summary = score_run(out, {s.id: s for s in scenarios})
    print(f"{out}/report.md · score {summary['all']['score']:.2f} · hard fails {summary['all']['hard_fails']}"
          f" · judges ${meta.get('cost', 0):.4f}")  # fmt: skip
    return out


def split_live(scenarios: list[LiveScenario]) -> dict[str, list[str]]:
    """Deal each language's scenarios, sorted by intent, train/val/test/train…: every split gets Darija (the
    model choice depends on it) and a spread of intents. (split.py deals per intent: with one scenario per
    group it put almost all Darija in train.)"""
    out = {"train": [], "val": [], "test": []}
    for lang in sorted({s.language for s in scenarios}):
        mine = sorted((s for s in scenarios if s.language == lang), key=lambda s: (s.intent, s.id))
        for s, name in zip(mine, cycle(PATTERN)):
            out[name].append(s.id)
    return {k: sorted(v) for k, v in out.items()}


async def rejudge(out: Path) -> float:
    """New judge verdicts for a saved run (after a judge fix), without running Live again. Returns the cost."""
    settings = load_settings()
    lm = make_lm(settings.judge_model, settings.openai_api_key, serving=False)
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    for r in records:  # one call at a time: Modal refuses many requests at once
        r["judges"] = await judge_live_call(r, lm)
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    meta = json.loads((out / "meta.json").read_text())
    cost = sum(h.get("cost") or 0 for h in lm.history)
    meta |= {"judges": True, "cost": meta.get("cost", 0) + cost}
    (out / "meta.json").write_text(json.dumps(meta))
    return cost


LABELS = DATASET.with_name("live_judge_labels.jsonl")


def agreement_report(labels_path: Path = LABELS, reports: Path = REPORTS) -> str:
    """Language judge vs labels (≥80% per language to trust it), and how often the facts extraction was right.
    A label's item is "<run dir>/<scenario>#<turn>"; verdicts come from that run's saved records (free)."""
    from shopeasy.evals.judges import agreement

    labels = [json.loads(line) for line in labels_path.read_text().splitlines() if line.strip()]
    verdicts = {}
    for run_dir in {lab["item"].split("/")[0] for lab in labels}:
        for line in (reports / run_dir / "results.jsonl").read_text().splitlines():
            r = json.loads(line)
            for i, v in (r.get("judges") or {}).items():
                verdicts[f"{run_dir}/{r['scenario']}#{i}"] = v
    lang = agreement(labels, verdicts, judges=("language_ok",))["language_ok"]
    facts = [lab["facts_ok"] for lab in labels if lab.get("facts_ok") is not None]
    lines = ["# Live judge check against labels", "", f"Labels: {len(labels)} (by {labels[0].get('by', '?')}).",
             "", "| language | n | language-match agreement |", "|---|---|---|"]  # fmt: skip
    lines += [
        f"| {k} | {v['n']} | {v['agreement']:.0%}{' ✓' if v['agreement'] >= 0.8 else ' ✗'} |"
        for k, v in lang.items()
    ]
    if facts:
        lines += [
            "",
            f"Facts extraction right (complete, nothing added): {sum(facts)}/{len(facts)} = {sum(facts) / len(facts):.0%}",
        ]
    lines += ["", "## Disagreements", ""]
    for lab in labels:
        v = verdicts.get(lab["item"], {})
        if "language_ok" in lab and v.get("language_ok") != lab["language_ok"]:
            lines.append(
                f"- **{lab['item']}** label {lab['language_ok']}, judge {v.get('language_ok')}: {lab.get('reason', '')}"
            )
    return "\n".join(lines) + "\n"


def freeze(dataset: Path = DATASET) -> dict:
    scenarios = load_live(dataset)
    splits = split_live(scenarios)
    splits["test_sha256"] = locked_hash(scenarios, splits["test"])
    dataset.with_name(dataset.stem + "_splits.json").write_text(json.dumps(splits, indent=1) + "\n")
    return splits


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=load_settings().live_model)
    p.add_argument("--dataset", type=Path, default=DATASET)
    p.add_argument("--split", default="val")
    p.add_argument("--ids", help="comma-separated scenario ids (instead of --split)")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--judges", action="store_true", help="PAID: language and relay judges")
    p.add_argument("--audio", action="store_true", help="L3: speak the turns from data/audio (l3_clips.yaml)")
    p.add_argument("--brain-delay", type=float, default=0.0, help="the fixture brain answers after this (s)")
    p.add_argument("--concurrency", type=int, default=3, help="parallel Live sessions (free tier: keep low)")
    p.add_argument("--settle", type=float, default=3.0, help="seconds of quiet that end a turn")
    p.add_argument("--turn-timeout", type=float, default=20.0, help="maximum seconds per scripted turn")
    p.add_argument("--reports", type=Path, default=REPORTS)
    p.add_argument("--rescore", type=Path, help="score a saved run again (free)")
    p.add_argument(
        "--rejudge", type=Path, help="PAID (cents): run the judges again on a saved run, then score"
    )
    p.add_argument("--freeze", action="store_true", help="write the train/val/test split with a locked test")
    p.add_argument("--agreement", action="store_true", help="free: judge verdicts vs live_judge_labels.jsonl")
    args = p.parse_args()
    if args.freeze:
        s = freeze(args.dataset)
        print({k: len(v) for k, v in s.items() if k != "test_sha256"})
    elif args.agreement:
        report = agreement_report()
        (REPORTS / "live_judge_agreement.md").write_text(report)
        print(report)
    elif args.rejudge:
        asyncio.run(rejudge(args.rejudge))
        summary = score_run(args.rejudge, {s.id: s for s in load_live(args.dataset)})
        print(f"{args.rejudge}/report.md · score {summary['all']['score']:.2f}")
    elif args.rescore:
        summary = score_run(args.rescore, {s.id: s for s in load_live(args.dataset)})
        print(f"{args.rescore}/report.md · score {summary['all']['score']:.2f}")
    else:
        asyncio.run(run(args))


if __name__ == "__main__":
    main()
