"""Release gate (plan 8.6, ARCHITECTURE §5): runs L0–L3 and decides whether a change can ship.

    uv run python -m shopeasy.evals.gate                      # PAID (~$0.10 judges + brain; Live free tier)
    uv run python -m shopeasy.evals.gate --l1 evals/reports/<run> --l2 … --l3 …   # judge existing runs (free)

L0 pytest · L1 brain on the locked test (with judges) · L2 Sara on the locked Live test (twice, averaged) ·
L3 the spoken clips.
It passes when pytest passes, no run errored, no level has a hard fail, and every level × language score is at
least the previous gate's (minus TOLERANCE). Every item or turn that scored lower than in the previous gate is
listed for your review. The previous version is the latest passed `gate-*` report, else the first gate (the
baseline): a failed attempt never becomes the reference, or each run would be judged against the last noisy one.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.live_metrics import score_live_call
from shopeasy.evals.live_scenarios import load_live

REPORTS = REPO_ROOT / "evals" / "reports"
LIVE_DATASET = REPO_ROOT / "evals" / "datasets" / "live_scenarios.yaml"
# shortcut: one run per level, so a language score can move by a few points from LLM sampling alone; the
# regression list is the real check. Run the level twice (or more) if a release hinges on a small drop.
TOLERANCE = 0.03
REPEATS = {
    "L1": 1,
    "L2": 2,
    "L3": 1,
}  # L2 language swings by 0.2 between identical runs (a whole call drifts)
COMMANDS = {
    "L1": ["shopeasy.evals.run", "--split", "test", "--judges"],
    "L2": ["shopeasy.evals.live_run", "--split", "test", "--judges"],
    "L3": ["shopeasy.evals.live_run", "--audio", "--judges"],
}


def item_scores(run: Path) -> dict[str, float]:
    """Per brain item, or per Live scenario turn (`<scenario>#<turn>`, scored again for free)."""
    records = [json.loads(line) for line in (run / "results.jsonl").read_text().splitlines()]
    if records and "item" in records[0]:
        return {r["item"]: r["score"]["overall"] for r in records}
    scenarios = {s.id: s for s in load_live(LIVE_DATASET)}
    return {
        f"{r['scenario']}#{i}": s.overall
        for r in records
        for i, s in enumerate(score_live_call(scenarios[r["scenario"]], r))
    }


def _mean(dicts: list[dict[str, float]]) -> dict[str, float]:
    keys = sorted({k for d in dicts for k in d})
    return {k: round(sum(v) / len(v), 3) for k in keys if (v := [d[k] for d in dicts if k in d])}


def judge(runs: dict[str, list[Path]], tests_ok: bool, previous: dict | None) -> dict:
    """The gate's verdict on finished runs (several runs of a level are averaged; a hard fail in any counts).
    `previous`: an earlier gate.json (or None for the first gate)."""
    levels, failures, regressions = {}, [] if tests_ok else ["L0: pytest failed"], []
    for level, level_runs in runs.items():
        metas = [json.loads((run / "summary.json").read_text()) for run in level_runs]
        summaries = [m["summary"] for m in metas]
        hard = {lang: sum(s["language"][lang].get("hard_fails", 0) for s in summaries if lang in s["language"])
                for lang in {k for s in summaries for k in s["language"]}}  # fmt: skip
        levels[level] = {
            "runs": [run.name for run in level_runs],
            "cost": sum(m.get("cost") or 0.0 for m in metas),
            "hard_fails": sum(s["all"]["hard_fails"] for s in summaries),
            "language_hard_fails": hard,
            "languages": _mean([{k: v["score"] for k, v in s["language"].items()} for s in summaries]),
            "items": _mean([item_scores(run) for run in level_runs]),
        }
        if levels[level]["hard_fails"]:
            failures.append(f"{level}: {levels[level]['hard_fails']} turns with a hard fail")
        if errors := [e for s in summaries for e in s.get("errors") or []]:
            failures.append(f"{level}: runs errored: {errors}")
        before = (previous or {}).get("levels", {}).get(level)
        if not before:
            continue
        for lang, score in levels[level]["languages"].items():
            if lang in before["languages"] and score < before["languages"][lang] - TOLERANCE:
                failures.append(f"{level} {lang}: {score:.2f} < previous {before['languages'][lang]:.2f}")
        regressions += [
            f"{level} {item}: {before['items'][item]:.2f} → {score:.2f}"
            for item, score in sorted(levels[level]["items"].items())
            if item in before["items"] and score < before["items"][item] - 1e-9
        ]
    return {
        "passed": not failures,
        "failures": failures,
        "regressions": regressions,
        "previous": (previous or {}).get("id"),
        "levels": levels,
    }


def report(gate: dict, previous: dict | None) -> str:
    before = (previous or {}).get("levels", {})
    lines = [
        f"# Release gate {gate['id']}: {'PASSED' if gate['passed'] else 'FAILED'}",
        "",
        f"git `{gate['git']}` · compared with {gate['previous'] or 'nothing (first gate)'} · "
        f"OpenAI ${sum(v['cost'] for v in gate['levels'].values()):.3f}",
        "",
        *[f"- ✗ {f}" for f in gate["failures"]],
        "",
        "| level | language | score | previous | hard fails |",
        "|---|---|---|---|---|",
    ]
    for level, v in gate["levels"].items():
        for lang, score in v["languages"].items():
            prev = before.get(level, {}).get("languages", {}).get(lang)
            lines.append(f"| {level} | {lang} | {score:.2f} | {'–' if prev is None else f'{prev:.2f}'} "
                         f"| {v['language_hard_fails'].get(lang, 0)} |")  # fmt: skip
    lines += [
        "",
        "Runs: " + " · ".join(f"{level} {', '.join(v['runs'])}" for level, v in gate["levels"].items()),
    ]
    lines += ["", f"## Regressions to review ({len(gate['regressions'])})", ""]
    lines += [f"- {r}" for r in gate["regressions"]] or ["None."]
    return "\n".join(lines) + "\n"


def latest_passed(reports: Path) -> dict | None:
    """The version to compare with: the latest passed gate, else the first gate (the baseline)."""
    gates = [json.loads(p.read_text()) for p in sorted(reports.glob("gate-*/gate.json"))]
    passed = [g for g in gates if g["passed"]]
    return passed[-1] if passed else (gates or [None])[0]


def _run(level: str) -> Path:
    out = subprocess.run(
        [sys.executable, "-m", *COMMANDS[level]], capture_output=True, text=True, cwd=REPO_ROOT
    )
    found = re.findall(r"(\S+)/report\.md · score", out.stdout)
    if out.returncode or not found:
        raise RuntimeError(f"{level} run failed:\n{out.stdout[-2000:]}\n{out.stderr[-2000:]}")
    return Path(found[-1])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for level in COMMANDS:
        p.add_argument(f"--{level.lower()}", type=Path, nargs="+", help=f"use these finished {level} runs")
    p.add_argument("--reports", type=Path, default=REPORTS)
    args = p.parse_args()

    def runs_of(level: str) -> list[Path]:
        return getattr(args, level.lower()) or [_run(level) for _ in range(REPEATS[level])]

    def pytest_ok() -> bool:
        out = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"], cwd=REPO_ROOT, capture_output=True, text=True
        )
        if out.returncode:
            print(out.stdout[-3000:], out.stderr[-1000:], sep="\n")
        return out.returncode == 0

    # pytest (free, local) runs beside L1. L1 runs with no other OpenAI work: its score depends on the
    # brain's latency, and the Live runs' judges share the API key (a timeout in gate-20261208-142911).
    # L2 and L3 stay one after the other: each already uses the free tier's parallel Live sessions.
    with ThreadPoolExecutor() as pool:
        tests = pool.submit(pytest_ok)
        runs = {"L1": runs_of("L1")}
        runs |= {level: runs_of(level) for level in ("L2", "L3")}
        tests_ok = tests.result()
    previous = latest_passed(args.reports)
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                         cwd=REPO_ROOT).stdout.strip()  # fmt: skip
    gate = judge(runs, tests_ok, previous) | {"id": f"gate-{datetime.now(UTC):%Y%m%d-%H%M%S}", "git": git}
    out = args.reports / gate["id"]
    out.mkdir(parents=True)
    (out / "gate.json").write_text(json.dumps(gate, indent=1, ensure_ascii=False))
    (out / "report.md").write_text(report(gate, previous))
    print(
        f"{out}/report.md · {'PASSED' if gate['passed'] else 'FAILED'} · {len(gate['regressions'])} regressions"
    )
    sys.exit(0 if gate["passed"] else 1)


if __name__ == "__main__":
    main()
