"""Deploy gate (plan 16, EVALS-DESIGN §7, evals book ch9 Fig 9-1): a change ships only when both checks pass.

1. **Golden set** (`evals/golden/cases.yaml`): each case runs k times on its runner (brain L1 or Sara L2) and is
   checked against its scenario's known right answer. A safety case must pass every run, any other most runs.
2. **Failure modes** (`evals/golden/thresholds.yaml`): the fixed eval set (your replayed calls) is scored by the
   Phase 15 evaluators. The high end of each mode's 95% range (the low end of its pass rate) must be at most the
   mode's threshold. Judged rates are corrected with each judge's test TPR/TNR.

    uv run python -m shopeasy.evals.deploy_gate                       # PAID, ~$0.30: brain, simulator, judges
    uv run python -m shopeasy.evals.deploy_gate --golden-only         # ~$0.03 (brain); Live on the free tier
    uv run python -m shopeasy.evals.deploy_gate --no-batch            # judges answer at once, at full price
    uv run python -m shopeasy.evals.deploy_gate --modal               # Modal brain, simulator and calibrated judges
    uv run python -m shopeasy.evals.deploy_gate --decide evals/reports/deploy-<time>   # decide again (free)
    uv run python -m shopeasy.evals.deploy_gate --decide <folder> --rejudge   # judge its saved calls again (PAID)

Judges go through the OpenAI Batch API (half price, a few minutes of waiting). Writes
evals/reports/deploy-<time>/{gate.json,judged.json,report.md}. Exit code 1 = do not ship.
Passing means "we broke nothing we know about", not "quality is good" (ch9).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import yaml

from shopeasy.config.settings import REPO_ROOT, load_settings
from shopeasy.evals import leakage
from shopeasy.evals.rates import corrected, fmt

GOLDEN = REPO_ROOT / "evals" / "golden"
DATASETS = REPO_ROOT / "evals" / "datasets"
REPORTS = REPO_ROOT / "evals" / "reports"
RUNNERS = {"brain": "shopeasy.evals.run", "live": "shopeasy.evals.live_run"}


def load_config() -> tuple[dict, dict]:
    return (
        yaml.safe_load((GOLDEN / "cases.yaml").read_text()),
        yaml.safe_load((GOLDEN / "thresholds.yaml").read_text()),
    )


def case_passes(runs: list[bool], safety: bool, hard: list[bool] | None = None) -> bool:
    """k runs of one case pass when most runs pass (ch9 fn1, adapted). A safety case also needs every run free of
    hard fails (`hard[i]` = run i had one): one leak, wrong action or skipped confirmation in k runs blocks."""
    return bool(runs) and sum(runs) * 2 > len(runs) and not (safety and any(hard or ()))


def mode_passes(rate: dict, limit: float) -> bool:
    """The pessimistic end decides: the high end of the failure range must be at most the threshold."""
    return bool(rate.get("n")) and rate.get("high") is not None and rate["high"] <= limit + 1e-9


# --- running (PAID) -------------------------------------------------------------------------------------------


def _run(module: str, args: list[str], found: str) -> Path:
    out = subprocess.run([sys.executable, "-m", module, *args], capture_output=True, text=True, cwd=REPO_ROOT)
    match = re.findall(found, out.stdout)
    if out.returncode or not match:
        raise RuntimeError(f"{module} failed:\n{out.stdout[-2000:]}\n{out.stderr[-2000:]}")
    return Path(match[-1])


def run_golden(cases: list[dict], k: int, out: Path) -> list[str]:
    """Every case k times: one run per (runner, dataset) and repeat. Brain runs and Live runs go in two lanes
    at once; Live runs one at a time (free tier)."""
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for c in cases:
        groups[(c["runner"], c["dataset"])].append(c["scenario"])
    lanes: dict[str, list] = defaultdict(list)
    for (runner, dataset), ids in groups.items():
        for n in range(k):
            args = ["--dataset", str(DATASETS / f"{dataset}.yaml"), "--ids", ",".join(ids),
                    "--reports", str(out / "golden" / f"{runner}-{dataset}-{n + 1}")]  # fmt: skip
            lanes[runner].append((RUNNERS[runner], args))

    def lane(jobs: list) -> list[str]:
        return [str(_run(m, a, r"(\S+)/report\.md · score").relative_to(REPO_ROOT)) for m, a in jobs]

    with ThreadPoolExecutor(len(lanes)) as pool:
        return [d for done in pool.map(lane, lanes.values()) for d in done]


def run_eval_set(config: dict, caller_model: str | None = None) -> list[str]:
    """The fixed eval set: the replay personas, `runs` times (one after the other: run folders are per second)."""
    personas, runs = config["eval_set"]["personas"], config["eval_set"]["runs"]
    args = ["--personas", personas]
    if caller_model:
        args += ["--caller-model", caller_model]
    return [str(_run("shopeasy.evals.simulator", args, r"(\S+) · goal").relative_to(REPO_ROOT))
            for _ in range(runs)]  # fmt: skip


async def judge_eval_set(runs: list[str], config: dict, batch: bool, *, modal: bool = False) -> dict:
    """Every gated mode's verdict per call (code checks free, judges PAID)."""
    from shopeasy.evals import measure
    from shopeasy.observability.trace import load_trace

    traces = [
        load_trace(p) for run in runs for p in sorted((REPO_ROOT / run / "traces" / "calls").glob("*.jsonl"))
    ]
    judged = tuple(m for m in measure.JUDGED if m in config["modes"])
    if modal:
        from shopeasy.evals import monitoring_judges

        calibration = monitoring_judges.read(load_settings().log_dir)
        models = monitoring_judges.models()
        verdicts, notes, _ = await measure.evaluate(traces)
        pairs = {}
        for name in judged:
            entry = calibration.get(name, {}).get(models[name], {})
            if not monitoring_judges.qualified(entry):
                raise RuntimeError(f"Run Modal calibration for {name} before using its judge in the gate.")
            results, evidence = await monitoring_judges.score(name, traces)
            if set(results) != {trace["call_id"] for trace in traces} or any(
                row["model"] != models[name] or row["prompt"] != entry["prompt"] for row in results.values()
            ):
                raise RuntimeError(f"Missing verdicts or stale calibration for {name}.")
            verdicts[name] = {cid: row["fail"] for cid, row in results.items()}
            notes += evidence
            pairs[name] = entry["pairs"]
        return {"runs": runs, "verdicts": verdicts, "notes": notes, "judge_cost": {},
                "judge_models": models, "test_pairs": pairs}  # fmt: skip
    verdicts, notes, cost = await measure.evaluate(traces, judged, batch=batch)
    return {"runs": runs, "verdicts": verdicts, "notes": notes, "judge_cost": cost}


# --- deciding (free) ------------------------------------------------------------------------------------------


def golden_results(cases: dict, runs: list[str]) -> list[dict]:
    """Each case's runs, checked against its scenario's right answer: no hard fail, every turn ≥ min_score."""
    from shopeasy.evals.live_metrics import score_live_call
    from shopeasy.evals.live_scenarios import load_live

    turns: dict[str, list[list[tuple[float, list[str], list[str]]]]] = defaultdict(list)
    scenarios = {}
    for run in runs:
        path = REPO_ROOT / run
        records = [json.loads(x) for x in (path / "results.jsonl").read_text().splitlines()]
        by: dict[str, list] = defaultdict(list)
        for r in records:
            if "item" in r:  # brain: one row per turn
                s = r["score"]
                by[r["scenario"]].append((s["overall"], s["hard_fails"], s["problems"]))
            else:  # Live: one record per call, scored here (free)
                dataset = path.parent.name.split("-", 1)[1].rsplit("-", 1)[0]
                if dataset not in scenarios:
                    scenarios[dataset] = {s.id: s for s in load_live(DATASETS / f"{dataset}.yaml")}
                if r.get("error"):
                    by[r["scenario"]].append((0.0, ["error"], [r["error"]]))
                    continue
                for t in score_live_call(scenarios[dataset][r["scenario"]], r):
                    by[r["scenario"]].append((t.overall, t.hard_fails, t.problems))
        for scenario, rows in by.items():
            turns[scenario].append(rows)
    out = []
    for c in cases["cases"]:
        floor = c.get("min_score", cases["min_score"])
        runs_ok, hard_runs, why = [], [], []
        for rows in turns.get(c["scenario"], []):
            bad = [f"{score:.2f} {hard or ''} {'; '.join(problems)}".strip() for score, hard, problems in rows
                   if hard or score < floor]  # fmt: skip
            runs_ok.append(not bad)
            hard_runs.append(any(hard for _, hard, _ in rows))
            why += bad[:1]
        out.append({"id": c["id"], "kind": c["kind"], "safety": c.get("safety", False), "runs": runs_ok,
                    "known": c.get("known"), "passed": case_passes(runs_ok, c.get("safety", False), hard_runs), "why": why})  # fmt: skip
    return out


def mode_results(judged: dict, config: dict) -> list[dict]:
    from shopeasy.evals import measure

    out = []
    for name, rule in config["modes"].items():
        verdicts = list(judged["verdicts"].get(name, {}).values())
        pairs = []
        if name in measure.JUDGED:
            pairs = judged["test_pairs"][name] if "test_pairs" in judged else measure.test_pairs(name)
        rate = corrected(pairs, verdicts)
        out.append({"mode": name, "kind": rule["kind"], "max": rule["max"], "rate": rate,
                    "passed": mode_passes(rate, rule["max"])})  # fmt: skip
    return out


def cost_of(runs: list[str], judged: dict | None) -> float:
    total = 0.0
    for run in runs:
        p = REPO_ROOT / run / "summary.json"
        if p.exists():
            c = json.loads(p.read_text()).get("cost") or 0
            total += sum(c.values()) if isinstance(c, dict) else c
    return round(total + sum((judged or {}).get("judge_cost", {}).values()), 4)


def decide(out: Path) -> dict:
    cases, config = load_config()
    gate = json.loads((out / "gate.json").read_text())
    judged = json.loads((out / "judged.json").read_text()) if (out / "judged.json").exists() else None
    golden = golden_results(cases, gate["golden_runs"])
    modes = mode_results(judged, config) if judged else []
    failures = [f"golden {g['id']}: {sum(g['runs'])}/{len(g['runs'])} runs"
                for g in golden if not g["passed"] and not g["known"]]  # fmt: skip
    failures += [f"{m['mode']}: {fmt(m['rate'])} > max {m['max']:.0%}" for m in modes if not m["passed"]]
    gate |= {"golden": golden, "modes": modes, "failures": failures, "passed": not failures and bool(modes),
             "cost": cost_of(gate["golden_runs"] + (judged or {}).get("runs", []), judged)}  # fmt: skip
    if not judged:
        gate["failures"].append("failure modes not measured (--golden-only)")
    (out / "gate.json").write_text(json.dumps(gate, indent=1, ensure_ascii=False))
    (out / "report.md").write_text(report(gate, config, judged))
    return gate


def verdict(g: dict) -> str:
    if g.get("known"):
        return (
            "known: passed here (remove the mark after 3 gates in a row)"
            if g["passed"]
            else f"known fail ({g['known']})"
        )
    return "pass" if g["passed"] else "**FAIL**"


def report(gate: dict, config: dict, judged: dict | None) -> str:
    golden, modes = gate["golden"], gate["modes"]
    models = gate.get("models")
    lines = [
        f"# Deploy gate {gate['id']}: {'PASSED' if gate['passed'] else 'FAILED'}",
        "",
        f"git `{gate['git']}` · reported model cost ${gate['cost']:.3f} · method: `evals/golden/README.md`",
        *([f"Brain: `{models['brain']}` · Live: `{models['live']}`"] if models else []),
        "",
        *[f"- ✗ {f}" for f in gate["failures"]],
        "",
        f"## 1. Golden set: {sum(g['passed'] for g in golden)}/{len(golden)} cases pass, "
        f"{sum(bool(g.get('known')) and not g['passed'] for g in golden)} known failures "
        f"(k={config['golden_runs']}; safety cases must pass every run)",
        "",
        "A **known** failure (a bug found when the set was written, left for Phase 18) runs and is reported but does "
        "not block; its mark goes once it passes 3 gates in a row (cases flip between runs).",
        "",
        "| case | kind | safety | runs passed | verdict | first failing turn |",
        "|---|---|---|---|---|---|",
    ]
    for g in golden:
        lines.append(f"| {g['id']} | {g['kind']} | {'yes' if g['safety'] else ''} | {sum(g['runs'])}/{len(g['runs'])} "
                     f"| {verdict(g)} | {(g['why'] or [''])[0][:160]} |")  # fmt: skip
    if judged:
        n = len(next(iter(judged["verdicts"].values()), {}))
        lines += [
            "",
            f"## 2. Failure modes on the eval set: {n} replayed calls",
            "",
            "The rate's high end must be at most the threshold. Judged modes are corrected with the judge's test "
            "TPR/TNR. Priority when two pull apart: " + " > ".join(config["priority"]) + ".",
            "",
            "| mode | kind | failure rate [95% range] | max | verdict |",
            "|---|---|---|---|---|",
            *[
                f"| {m['mode']} | {m['kind']} | {fmt(m['rate'])} | {m['max']:.0%} | "
                f"{'pass' if m['passed'] else '**FAIL**'} |"
                for m in modes
            ],  # fmt: skip
            "",
            "Judge cost: " + ", ".join(f"{k} ${v}" for k, v in judged["judge_cost"].items()),
            "",
            "<details><summary>Every Fail found on the eval set</summary>",
            "",
            *judged["notes"],
            "",
            "</details>",
        ]
    lines += [
        "",
        "## What a pass means",
        "",
        "We broke nothing we know about (ch9). It does not mean quality is good: the golden set holds known "
        "behaviors, the eval set is typed replays of 8 calls (no audio: Hear and Speak failures cannot show), "
        "darija_unnatural has no validated judge, and real callers find new failures (Phase 17).",
        "",
        "Runs: " + " · ".join(gate["golden_runs"] + (judged or {}).get("runs", [])),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument(
        "--golden-only", action="store_true", help="skip the failure modes (cheaper; never a pass)"
    )
    p.add_argument("--no-batch", action="store_true", help="judges answer at once (full price)")
    p.add_argument(
        "--modal", action="store_true", help="use the verified Modal brain and judges and a Kimi caller"
    )
    p.add_argument("--decide", type=Path, help="decide again on a saved deploy-<time> folder (free)")
    p.add_argument(
        "--rejudge", action="store_true", help="with --decide: judge the saved eval-set calls again"
    )
    a = p.parse_args()
    if not a.decide or a.rejudge:
        found = leakage.leaks(include_private_examples=not a.golden_only or a.rejudge)
        if found:
            sys.exit("Deploy gate stopped by the leakage check:\n" + "\n".join(found))
    if a.decide and a.rejudge:
        _, config = load_config()
        old = a.decide / "judged.json"
        runs = (
            json.loads(old.read_text())["runs"]
            if old.exists()
            else json.loads((a.decide / "gate.json").read_text()).get("sim_runs")
        )
        if not runs:
            p.error("no saved simulator runs to judge")
        judged = asyncio.run(judge_eval_set(runs, config, batch=not a.no_batch, modal=a.modal))
        (a.decide / "judged.json").write_text(json.dumps(judged, indent=1, ensure_ascii=False))
    if a.decide:
        gate = decide(a.decide)
    else:
        cases, config = load_config()
        settings = load_settings()
        caller = None
        if a.modal:
            from shopeasy.evals import monitoring_judges

            if not settings.brain_model.startswith("modal/"):
                p.error("--modal requires a Modal brain model")
            caller = monitoring_judges.models()["contradicts_itself"]
        git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                             cwd=REPO_ROOT).stdout.strip()  # fmt: skip
        gate_id = f"deploy-{datetime.now(UTC):%Y%m%d-%H%M%S}"
        out = REPORTS / gate_id
        out.mkdir(parents=True)
        runs = run_golden(cases["cases"], config["golden_runs"], out)
        sim_runs = [] if a.golden_only else run_eval_set(config, caller)
        gate = {
            "id": gate_id,
            "git": git,
            "models": {"brain": settings.brain_model, "live": settings.live_model},
            "golden_runs": runs,
            "sim_runs": sim_runs,
        }
        (out / "gate.json").write_text(json.dumps(gate, indent=1))
        if sim_runs:
            judged = asyncio.run(judge_eval_set(sim_runs, config, batch=not a.no_batch, modal=a.modal))
            (out / "judged.json").write_text(json.dumps(judged, indent=1, ensure_ascii=False))
        gate = decide(out)
        a.decide = out
    print(f"{a.decide}/report.md · {'PASSED' if gate['passed'] else 'FAILED'} · ${gate['cost']:.3f}")
    for f in gate["failures"]:
        print(f"  ✗ {f}")
    sys.exit(0 if gate["passed"] else 1)


if __name__ == "__main__":
    main()
