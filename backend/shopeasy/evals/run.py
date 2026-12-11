"""Run the brain scenarios (L1) and report per language and intent (plan 4.9, book E1/D13).

Each scenario is one call through Live's code path (`CallTools.ask_brain`) on a scratch copy of the shop,
verified as its demo customer. Every turn gets the code metrics, FAQ turns a semantic similarity, and
with --judges the LLM judges (only meaningful once validated, plan 4.7).

    uv run python -m shopeasy.evals.run --split val,test              # PAID (brain + query embeddings)
    uv run python -m shopeasy.evals.run --split val,test --judges     # PAID (+ judge model)
    uv run python -m shopeasy.evals.run --fake --split val            # free plumbing check

Writes evals/reports/<run>/{results.jsonl,summary.json,report.md} and logs to MLflow when it runs.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import dspy

from shopeasy.brain.cli import YES, open_call
from shopeasy.brain.fake_lm import demo_respond, scripted_lm
from shopeasy.brain.lm import make_lm
from shopeasy.config import Settings, load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.judges import Judges, Similarity, answer_text, applies, tool_data
from shopeasy.evals.metrics import score_turn, summarize
from shopeasy.evals.scenarios import Scenario, load
from shopeasy.evals.split import check_locked

DATASET = REPO_ROOT / "evals" / "datasets" / "brain_scenarios.yaml"
REPORTS = REPO_ROOT / "evals" / "reports"


async def run_scenario(
    settings: Settings,
    scenario: Scenario,
    lm: dspy.LM,
    *,
    real: bool,
    similarity,
    judges,
    judge_lm,
    log_dir: Path | None = None,
) -> list[dict]:
    rows = []
    async with open_call(
        settings,
        lambda _: None,
        customer=scenario.customer,
        real=real,
        lm=lm,
        poison=scenario.poison,
        log_dir=log_dir,
        trace={"scenario": scenario.id, "language": scenario.language},
    ) as tools:
        for n, turn in enumerate(scenario.turns):
            tools._emit(
                "transcript", {"role": "customer", "text": turn.customer_words}
            )  # as a real call's trace
            tools.note_customer_turn()
            started = time.perf_counter()
            updates = [
                u async for u in tools.ask_brain(turn.request_en, turn.customer_words, scenario.language)
            ]
            latency = time.perf_counter() - started
            live, pred, flags = updates[-1], tools.last_brain, tools.last_flags
            case_file = tools.case_file  # what the brain was given this turn (reset after an action)
            sim = (
                similarity(live.get("say", ""), turn.gold_answer) if turn.gold_answer and similarity else None
            )
            score = score_turn(
                turn, pred, live, flags, latency_s=latency, similarity=sim, case_file=bool(case_file)
            )
            shop_calls = pred.shop_calls if pred else []
            row = {
                "item": f"{scenario.id}#{n}",
                "scenario": scenario.id,
                "language": scenario.language,
                "intent": scenario.intent,
                "difficulty": scenario.difficulty,
                "customer_words": turn.customer_words,
                "request_en": turn.request_en,
                "live": live,
                "supervisor_calls": pred.calls if pred else [],
                "injection": pred.injection if pred else None,
                "proposal": pred.proposal.model_dump() if pred and pred.proposal else None,
                "lm_calls": pred.lm_calls if pred else 0,
                "brain_ok": pred is not None,
                "latency_s": latency,
                "shop_calls": [
                    {k: c.get(k) for k in ("job", "specialist", "tool", "args", "error")} for c in shop_calls
                ],
                "similarity": sim,
                "case_file": bool(case_file),
                "data": tool_data(shop_calls, case_file),
                "flags": [f.kind for f in flags],
                "score": score.as_dict(),
                "notes": scenario.notes,
            }
            if judges is not None and applies(row["data"]):
                with dspy.context(lm=judge_lm):
                    v = await judges.acall(customer_words=turn.customer_words, request=turn.request_en,
                                           data=row["data"], answer=answer_text(live))  # fmt: skip
                row["judges"] = {"grounded": v.grounded, "resolved": v.resolved,
                                 "grounded_why": v.grounded_why, "resolved_why": v.resolved_why}  # fmt: skip
            rows.append(row)
            if live.get("next_action") == "confirm_action" and live.get("proposal_id"):
                await tools.confirm_action(live["proposal_id"], "yes" in YES)  # later turns see the result
    if rows and tools.ticket_summary:  # written after the call by open_call (plan 6.3): read it
        rows[-1]["ticket_summary"] = tools.ticket_summary
    return rows


def report_md(run_id: str, meta: dict, summary: dict, rows: list[dict]) -> str:
    def table(group: str) -> list[str]:
        out = [
            f"| {group} | n | score | hard fails | LM calls | p50 s | p95 s |",
            "|---|---|---|---|---|---|---|",
        ]
        for k, s in summary[group].items():
            out.append(
                f"| {k} | {s['n']} | {s['score']:.2f} | {s['hard_fails']} | {s['lm_calls']} | {s['p50_s']} | {s['p95_s']} |"
            )
        return out

    a = summary["all"]
    lines = [
        f"# Brain eval {run_id}",
        "",
        f"Model `{meta['model']}` · splits {meta['splits']} · {a['n']} turns · score **{a['score']:.2f}** · "
        f"hard fails **{a['hard_fails']}** · p50 {a['p50_s']} s / p95 {a['p95_s']} s · cost ${meta['cost']:.4f} · "
        f"git {meta['git']}",
        "",
        *table("language"),
        "",
        *table("intent"),
    ]
    judged = [r for r in rows if "judges" in r]
    if judged:
        g = sum(r["judges"]["grounded"] for r in judged) / len(judged)
        res = sum(r["judges"]["resolved"] for r in judged) / len(judged)
        lines += [
            "",
            f"Judges on {len(judged)} specialist answers (see evals/reports/judge_agreement.md): "
            f"grounded {g:.0%} · resolved {res:.0%}",
        ]
    worst = sorted(rows, key=lambda r: r["score"]["overall"])
    lines += ["", "## Lowest scores (start of error analysis)", ""]
    for r in worst[:15]:
        if r["score"]["overall"] >= 1:
            break
        lines.append(f"- **{r['item']}** ({r['language']}, {r['intent']}) {r['score']['overall']:.2f}"
                     f"{' HARD ' + str(r['score']['hard_fails']) if r['score']['hard_fails'] else ''}: "
                     + "; ".join(r["score"]["problems"]) + f" — say: “{r['live'].get('say', r['live'])}”")  # fmt: skip
    return "\n".join(lines) + "\n"


async def run(args) -> Path:
    settings = load_settings()
    scenarios = load(args.dataset)
    splits = json.loads(args.dataset.with_name(args.dataset.stem + "_splits.json").read_text())
    check_locked(scenarios, splits)  # never evaluate on a silently edited test set
    wanted = (
        set(args.ids.split(",")) if args.ids else {i for name in args.split.split(",") for i in splits[name]}
    )
    chosen = [s for s in scenarios if s.id in wanted][: args.limit or None]
    real = not args.fake
    lm = (
        make_lm(
            settings.brain_model,
            settings.openai_api_key,
            serving=True,
            reasoning_effort=settings.brain_reasoning_effort,
        )
        if real
        else scripted_lm(demo_respond)[0]
    )
    judge_lm = (
        dspy.LM(settings.judge_model, api_key=settings.openai_api_key, temperature=1.0, max_tokens=16000)
        if args.judges
        else None
    )
    similarity = Similarity(
        settings.embedding_model if real else "fake",
        settings.search_cache_dir.parent / "eval-embeddings.json",
    )
    if real:
        try:  # traces for error analysis; before any dspy.context (decision 0001)
            from shopeasy.observability.events import enable_tracing

            enable_tracing(settings.mlflow_tracking_uri, "shopeasy-brain-evals")
        except Exception as e:
            print(f"MLflow tracing off: {e}")

    gate = asyncio.Semaphore(args.concurrency)
    run_id = datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + ("-fake" if args.fake else "")
    out = args.reports / run_id

    async def one(s: Scenario) -> list[dict]:
        async with gate:
            return await run_scenario(settings, s, lm, real=real, similarity=similarity,
                                      judges=Judges() if args.judges else None, judge_lm=judge_lm,
                                      log_dir=out / "traces")  # fmt: skip

    rows = [r for batch in await asyncio.gather(*(one(s) for s in chosen)) for r in batch]
    split_of = {i: name for name in ("train", "val", "test") for i in splits[name]}
    for r in rows:
        r["split"] = split_of[r["scenario"]]

    by_id = {s.id: s for s in chosen}
    from shopeasy.evals.metrics import TurnScore

    scored = [
        (by_id[r["scenario"]], TurnScore(**{k: v for k, v in r["score"].items() if k != "overall"}))
        for r in rows
    ]
    summary = summarize(scored)
    cost = sum(h.get("cost") or 0 for h in lm.history) + (
        sum(h.get("cost") or 0 for h in judge_lm.history) if judge_lm else 0
    )
    git = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT
    ).stdout.strip()
    meta = {"model": settings.brain_model if real else "fake", "splits": args.ids or args.split, "cost": cost, "git": git,
            "reasoning_effort": settings.brain_reasoning_effort}  # fmt: skip
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rows)
    )
    (out / "summary.json").write_text(json.dumps(meta | {"summary": summary}, indent=1))
    (out / "report.md").write_text(report_md(run_id, meta, summary, rows))
    if real:
        _log_mlflow(settings, run_id, meta, summary, out)
    print(
        f"{out}/report.md · score {summary['all']['score']:.2f} · hard fails {summary['all']['hard_fails']} · cost ${cost:.4f}"
    )
    return out


def rescore(out: Path, dataset: Path = DATASET) -> dict:
    """Score a finished run again with the current metrics, for free (no model calls)."""
    from shopeasy.core.gate import Flag
    from shopeasy.core.state import ProposalRef
    from shopeasy.evals.metrics import TurnScore

    scenarios = {s.id: s for s in load(dataset)}
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    scored = []
    for r in rows:
        scenario = scenarios[r["scenario"]]
        turn = scenario.turns[int(r["item"].split("#")[1])]
        pred = dspy.Prediction(calls=r["supervisor_calls"], injection=r["injection"], lm_calls=r["lm_calls"],
                               proposal=ProposalRef(**r["proposal"]) if r["proposal"] else None,
                               shop_calls=r["shop_calls"]) if r["brain_ok"] else None  # fmt: skip
        score = score_turn(turn, pred, r["live"], tuple(Flag(k) for k in r["flags"]),
                           latency_s=r["latency_s"], similarity=r["similarity"],
                           case_file=r.get("case_file", False))  # fmt: skip
        r["score"] = score.as_dict()
        scored.append((scenario, TurnScore(**{k: v for k, v in r["score"].items() if k != "overall"})))
    meta = {k: v for k, v in json.loads((out / "summary.json").read_text()).items() if k != "summary"}
    summary = summarize(scored)
    (out / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rows)
    )
    (out / "summary.json").write_text(json.dumps(meta | {"summary": summary}, indent=1))
    (out / "report.md").write_text(report_md(out.name, meta, summary, rows))
    return summary


def _log_mlflow(settings: Settings, run_id: str, meta: dict, summary: dict, out: Path) -> None:
    try:
        import mlflow

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        mlflow.set_experiment("shopeasy-brain-evals")
        with mlflow.start_run(run_name=run_id):
            mlflow.log_params({k: v for k, v in meta.items() if k != "cost"})
            metrics = {"score": summary["all"]["score"], "hard_fails": summary["all"]["hard_fails"],
                       "p50_s": summary["all"]["p50_s"], "p95_s": summary["all"]["p95_s"], "cost_usd": meta["cost"]}  # fmt: skip
            for group in ("language", "intent"):
                metrics |= {f"score_{group}_{k}": v["score"] for k, v in summary[group].items()}
            mlflow.log_metrics(metrics)
            mlflow.log_artifacts(str(out))
    except Exception as e:
        print(f"MLflow logging skipped: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--split", default="val", help="comma-separated: train, val, test")
    parser.add_argument("--fake", action="store_true", help="free scripted brain (plumbing only)")
    parser.add_argument("--judges", action="store_true", help="PAID: also run the LLM judges")
    parser.add_argument("--ids", help="comma-separated scenario ids (instead of --split)")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--reports", type=Path, default=REPORTS)
    parser.add_argument("--rescore", type=Path, help="score a finished run's directory again (free)")
    args = parser.parse_args()
    if args.rescore:
        s = rescore(args.rescore, args.dataset)["all"]
        print(f"{args.rescore}/report.md · score {s['score']:.2f} · hard fails {s['hard_fails']}")
    else:
        asyncio.run(run(args))


if __name__ == "__main__":
    main()
