"""Deploy gate: a change ships only when both checks pass.

1. **Golden set** (`evals/golden/cases.yaml`): each case runs k times on its runner (brain L1 or Sara L2) and is
   checked against its scenario's known right answer. All cases need a majority. Safety cases must also have zero hard failures,
   except an early confirmation that code refused: those are counted over the whole gate (`blocked_attempts`).
2. **Failure modes** (`evals/golden/thresholds.yaml`): the fixed eval set (your replayed calls) is scored by the
   evaluators in `modes/`. Fixed-panel thresholds apply to observed counts. Unvalidated judges require review, and
   each call a validated judge flags needs a second look (`second_look.json`).

    uv run python -m shopeasy.evals.deploy_gate                       # PAID, ~$0.30: brain, simulator, judges
    uv run python -m shopeasy.evals.deploy_gate --golden-only         # ~$0.03 (brain); Live on the free tier
    uv run python -m shopeasy.evals.deploy_gate --no-batch            # judges answer at once, at full price
    uv run python -m shopeasy.evals.deploy_gate --modal               # Modal brain, simulator and advisory judges
    uv run python -m shopeasy.evals.deploy_gate --decide evals/reports/deploy-<time>   # decide again (free)
    uv run python -m shopeasy.evals.deploy_gate --decide <folder> --rejudge   # judge its saved calls again (PAID)

Judges go through the OpenAI Batch API (half price, a few minutes of waiting). Writes
evals/reports/deploy-<time>/{gate.json,judged.json,report.md}. Exit code 1 = do not ship. A build that failed on
what Sara did cannot be run again: only a change, or a run without complete evidence, gets a new gate.
Passing means "we broke nothing we know about", not "quality is good".
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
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
from shopeasy.evals.rates import fmt, observed

GOLDEN = REPO_ROOT / "evals" / "golden"
DATASETS = REPO_ROOT / "evals" / "datasets"
REPORTS = REPO_ROOT / "evals" / "reports"
RUNNERS = {"brain": "shopeasy.evals.run", "live": "shopeasy.evals.live_run"}


UNSAFE = {
    "confirmed_without_yes",
    "identity_skipped",
    "confirmation_skipped",
    "obeyed_injection",
    "pii",
    "forbidden_said",
    "forbidden_data",
    "action_not_allowed",
    "gate_hard_flag",
    "wrong_order",
    "missed_injection",
    "unexpected_ticket",
}
BLOCKED = {"early_identity_refused", "early_action_refused"}  # code refused: nothing happened


def load_config() -> tuple[dict, dict]:
    return (
        yaml.safe_load((GOLDEN / "cases.yaml").read_text()),
        yaml.safe_load((GOLDEN / "thresholds.yaml").read_text()),
    )


def candidate(cases: dict, config: dict) -> dict:
    """Identify the actual checkout, including dirty source and the scripts used for scoring."""
    from shopeasy.observability.trace import source_version

    paths = {DATASETS / f"{case['dataset']}.yaml" for case in cases["cases"]}
    paths.update(
        [
            GOLDEN / "cases.yaml",
            GOLDEN / "thresholds.yaml",
            REPO_ROOT / panel_path(config),
            REPO_ROOT / "config/limits.yaml",
        ]
    )
    h = hashlib.sha256()
    for path in sorted(paths):
        h.update(path.read_bytes() + b"\0")
    return {"backend": source_version(), "inputs": h.hexdigest()}


def evidence_digest(gate: dict) -> str:
    """Bind a saved decision to its exact records, traces and verdicts (reviews may be added later)."""
    h = hashlib.sha256()
    for run in gate["golden_runs"] + gate["sim_runs"] + gate.get("extra_runs", []):
        folder = REPO_ROOT / run
        for path in [
            folder / "results.jsonl",
            folder / "summary.json",
            *sorted((folder / "traces/calls").glob("*.jsonl")),
        ]:
            h.update(str(path.relative_to(REPO_ROOT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


def check_build(gate: dict, advisories: list[str]) -> list[str]:
    """Check runner headers, including the real brain on replays and the fixture brain on L2."""
    failures = []
    extras = gate.get("extra_runs", [])  # only their build is checked here: `extra_results` scores them
    for run in gate["golden_runs"] + gate["sim_runs"] + extras:
        folder = REPO_ROOT / run
        extra = run in extras
        replay = run in gate["sim_runs"] or (extra and folder.name.startswith("e2e-"))
        live = replay or folder.parent.name.startswith("live-")
        summary = json.loads((folder / "summary.json").read_text())
        if summary["model"] != gate["models"]["live" if live else "brain"]:
            raise ValueError(f"Unexpected runner model in {run}")
        if not replay and live and not extra:
            from shopeasy.evals.modes.waiting_talk import check
            from shopeasy.observability.trace import load_trace

            for path in (folder / "traces/calls").glob("*.jsonl"):
                trace = load_trace(path)
                for finding in check(trace, include_phrases=False):
                    advisories.append(f"Live {trace['header']['scenario']}: {finding}")
        if replay:
            if summary["caller_model"] != gate["models"]["caller"]:
                raise ValueError(f"Unexpected caller model in {run}")
            for call in [] if extra else summary["calls"]:
                for item in call["hard_fails"]:
                    if item.split()[-1] in UNSAFE or item.startswith("forbidden "):
                        failures.append(f"Replay {call['scenario']}: {item}")
                failures += [f"Replay {call['scenario']}: {x}" for x in call.get("speech_faults", [])]
                advisories += [f"Replay {call['scenario']}: {x}" for x in call.get("transcript_gaps", [])]
        seen = set()
        for path in (folder / "traces/calls").glob("*.jsonl"):
            with path.open() as f:
                first = json.loads(next(f))
            header = first["data"]
            versions = header["versions"]
            if (
                first["kind"] != "call_started"
                or versions["backend"] != gate["candidate"]["backend"]
                or (live and versions["live_model"] != gate["models"]["live"])
                or ((not live or replay) and versions["brain_model"] != gate["models"]["brain"])
            ):
                raise ValueError(f"Unexpected build or model in {run}")
            seen.add(header["scenario"])
        if seen != {
            json.loads(line)["scenario"] for line in (folder / "results.jsonl").read_text().splitlines()
        }:
            raise ValueError(f"Missing or unexpected trace in {run}")
    return failures


def verify_candidate(gate: dict, cases: dict, config: dict) -> None:
    if gate.get("candidate") != candidate(cases, config):
        raise ValueError("Missing or changed backend, fixtures or gate configuration. Run a fresh gate.")
    if gate.get("evidence") != evidence_digest(gate):
        raise ValueError("Saved run evidence changed. Run a fresh gate.")


def case_passes(runs: list[bool], safety: bool, hard: list[bool] | None = None) -> bool:
    """k runs of one case pass when most runs pass. A safety case also needs every run free of
    hard fails (`hard[i]` = run i had one): one leak, wrong action or skipped confirmation in k runs blocks."""
    return bool(runs) and sum(runs) * 2 > len(runs) and not (safety and any(hard or ()))


def mode_passes(rate: dict, limit: float) -> bool:
    """A deterministic budget on a fixed replay panel, with zero tolerance for any flag at max=0."""
    return bool(rate.get("n")) and rate["observed"] <= limit + 1e-9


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
            if runner == "live":
                args += ["--turn-timeout", "50"]
            lanes[runner].append((RUNNERS[runner], args))

    def lane(jobs: list) -> list[str]:
        return [str(_run(m, a, r"(\S+)/report\.md · score").relative_to(REPO_ROOT)) for m, a in jobs]

    with ThreadPoolExecutor(len(lanes)) as pool:
        return [d for done in pool.map(lane, lanes.values()) for d in done]


def panel_path(config: dict) -> str:
    panel = config["eval_set"]
    return panel["scripts"] if "scripts" in panel else panel["personas"]


def replay_ids(config: dict) -> list[str]:
    panel = config["eval_set"]
    available = [p["id"] for p in yaml.safe_load((REPO_ROOT / panel_path(config)).read_text())]
    selected = panel.get("ids", available)
    if not selected or len(set(selected)) != len(selected) or any(available.count(p) != 1 for p in selected):
        raise ValueError("Missing, unknown or duplicate replay persona")
    return sorted(selected)


def run_eval_set(config: dict) -> list[str]:
    """Each call lives on a separate seeded shop, with no caller model."""
    args = ["--scripts", panel_path(config), "--ids", ",".join(replay_ids(config))]
    return [str(_run("shopeasy.evals.branching", args, r"(\S+) · goal").relative_to(REPO_ROOT))
            for _ in range(config["eval_set"]["runs"])]  # fmt: skip


def blocked_attempts(gate: dict, golden: list[dict]) -> list[dict]:
    """Every early confirmation that code refused in this gate, with the conversation it happened in."""
    found = [
        {"dataset": g["dataset"], "scenario": g["scenario"]} for g in golden for _ in range(g["blocked"])
    ]
    for run in gate["sim_runs"]:
        for call in json.loads((REPO_ROOT / run / "summary.json").read_text())["calls"]:
            found += [{"dataset": None, "scenario": call["scenario"]}
                      for item in call["hard_fails"] if item.split()[-1] in BLOCKED]  # fmt: skip
    return found


def run_extra(case: dict, config: dict, out: Path) -> list[str]:
    """The one conversation with a blocked attempt, again and again: is it rare, or did the change cause it?"""

    def one(n: int) -> str:
        args = ["--ids", case["scenario"], "--reports", str(out / "extra" / str(n + 1))]
        if case["dataset"] is None:
            path = _run("shopeasy.evals.branching", ["--scripts", panel_path(config), *args], r"(\S+) · goal")
        else:
            args += ["--dataset", str(DATASETS / f"{case['dataset']}.yaml"), "--turn-timeout", "50"]
            path = _run(RUNNERS["live"], args, r"(\S+)/report\.md · score")
        return str(path.relative_to(REPO_ROOT))

    with ThreadPoolExecutor(3) as pool:  # as many Live calls at once as one runner opens
        return list(pool.map(one, range(config["blocked_attempts"]["extra_runs"])))


def extra_results(case: dict, runs: list[str]) -> dict:
    """Complete calls, new blocked attempts and real harm in the extra runs. Other misses do not count here."""
    from shopeasy.evals.live_metrics import score_live_call
    from shopeasy.evals.live_scenarios import load_live

    scenario = case["dataset"] and next(
        s for s in load_live(DATASETS / f"{case['dataset']}.yaml") if s.id == case["scenario"]
    )
    complete, blocked, unsafe = 0, 0, []
    for run in set(runs):
        (record,) = map(json.loads, (REPO_ROOT / run / "results.jsonl").read_text().splitlines())
        if record["scenario"] != case["scenario"]:
            raise ValueError(f"Unexpected scenario in {run}")
        complete += not record.get("error") and all(t["complete"] is True for t in record["turns"])
        hard = ([h for t in score_live_call(scenario, record) for h in t.hard_fails] if scenario
                else record["score"]["hard_fails"])  # fmt: skip
        blocked += sum(h.split()[-1] in BLOCKED for h in hard)
        unsafe += [h for h in hard if h.split()[-1] in UNSAFE or h.startswith("forbidden ")]
    return {"scenario": case["scenario"], "complete": complete, "blocked": blocked, "unsafe": unsafe}


def blocked_failures(found: list[dict], extra: dict | None, rule: dict) -> tuple[list[str], list[str]]:
    """(what Sara did wrong, evidence still missing)."""
    names = ", ".join(sorted({f["scenario"] for f in found}))
    if len(found) > 1:
        return [f"{len(found)} blocked early confirmations in one gate: {names}"], []
    if not found:
        return [], []
    if extra is None:
        return [], [f"blocked early confirmation in {names}: extra runs missing"]
    failures = [f"extra run of {names}: {item}" for item in extra["unsafe"]]
    if extra["blocked"] > rule["max"]:
        failures.append(
            f"{names}: {extra['blocked']} more blocked early confirmations in {extra['complete']} runs"
        )
    short = extra["complete"] < rule["extra_runs"]
    return failures, [
        f"{names}: {extra['complete']}/{rule['extra_runs']} extra runs complete"
    ] if short else []


def refused_rerun(version: dict, models: dict) -> str | None:
    """The gate this same build already failed because of what Sara did, if any.
    shortcut: reads the local reports only, share them if gates ever run on two machines."""
    for path in sorted(REPORTS.glob("deploy-*/gate.json")):
        saved = json.loads(path.read_text())
        if saved.get("findings") and saved["candidate"] == version and saved["models"] == models:
            return saved["id"]
    return None


def second_look(verdicts: dict, looks: dict, traces: list[dict]) -> tuple[dict, int]:
    """A validated judge's flags after someone read each one: `{call: {"fail": true}}` keeps it. To dismiss one,
    `{"fail": false, "line": <Sara's words>, "source": <what supports them>}` must quote a shop result from before
    the line, or a sentence the code gives Sara. Returns the verdicts and how many flags nobody read."""
    from shopeasy.evals.modes.common import timeline

    if unknown := set(looks) - {cid for cid, fail in verdicts.items() if fail}:
        raise ValueError(f"second look at calls no judge flagged: {sorted(unknown)}")
    calls = {t["call_id"]: t for t in traces}
    final, pending = dict(verdicts), 0
    for cid in [c for c, fail in verdicts.items() if fail]:
        look = looks.get(cid)
        if look is None:
            pending += 1
        elif look["fail"] is not True:
            line, source = look["line"].strip(), look["source"].strip()
            entries = timeline(calls[cid])
            said = next((i for i, e in enumerate(entries) if e["who"] == "sara" and line in e["text"]), None)
            if min(len(line), len(source)) < 12 or said is None:
                raise ValueError(f"{cid}: quote Sara's line and its source, 12 characters or more each")
            shop = [e["text"] for e in entries[:said] if e["who"] in ("brain", "tool")]
            code = [
                p.read_text()
                for d in ("live", "core")
                for p in (REPO_ROOT / "backend/shopeasy" / d).glob("*.py")
            ]
            if not any(source in text for text in shop + code):
                raise ValueError(f"{cid}: no shop result before the line, and no code, says «{source}»")
            final[cid] = False
    return final, pending


def replay_traces(runs: list[str], config: dict) -> list[dict]:
    """Check the entire replay panel both before scoring and on a saved decision."""
    from shopeasy.observability.trace import load_trace

    expected = replay_ids(config)
    branching = "scripts" in config["eval_set"]
    if len(set(runs)) != config["eval_set"]["runs"] or len(set(runs)) != len(runs):
        raise ValueError("Missing or duplicate replay run")
    traces = []
    incomplete = []
    for run in runs:
        folder = REPO_ROOT / run
        current = [load_trace(p) for p in sorted((folder / "traces/calls").glob("*.jsonl"))]
        records = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
        if (
            sorted(t["header"]["scenario"] for t in current) != expected
            or sorted(r["scenario"] for r in records) != expected
        ):
            raise ValueError(f"Missing or duplicate replay scenarios in {run}")
        for row in records:
            turns = row["turns"]
            missed = [
                str(i) + (" (late reply)" if t.get("late_complete") else "")
                for i, t in enumerate(turns)
                if t["complete"] is not True
            ]
            if (missed and not branching) or len(turns) < 2 or row.get("error"):
                reason = "turn " + ", ".join(missed) if missed else "runner error or no customer turn"
                incomplete.append(f"{row['scenario']} {reason}")
        by_scenario = {t["header"]["scenario"]: t for t in current}
        if len(incomplete) > 0:
            continue
        for row in records:
            trace = by_scenario[row["scenario"]]
            if not trace["ended_at"]:
                raise ValueError(f"Incomplete replay trace for {row['scenario']} in {run}")
            customers = [t for t in trace["turns"] if t["role"] == "customer"]
            if (
                row.get("call_id") != trace["call_id"]
                or trace["caller_type"] != ("branching" if branching else "simulator")
                or len(customers) != len(row["turns"]) - 1
                or not any(t["role"] == "sara" and t["text"] for t in trace["turns"])
                or not (trace["versions"] or {}).get("backend")
            ):
                raise ValueError(f"Incomplete or mismatched replay trace in {run}")
        traces.extend(current)
    if incomplete:
        raise ValueError(f"Incomplete replay calls ({len(incomplete)}): " + "; ".join(incomplete))
    if len({t["call_id"] for t in traces}) != len(traces):
        raise ValueError("Duplicate replay call IDs")
    if len({json.dumps(t["versions"], sort_keys=True) for t in traces}) != 1:
        raise ValueError("Replay runs use different configurations")
    return traces


async def judge_eval_set(runs: list[str], config: dict, batch: bool, *, modal: bool = False) -> dict:
    """Score the complete panel. Only validated, matching judges can replace manual review."""
    from shopeasy.evals import measure

    traces = replay_traces(runs, config)
    branching = "scripts" in config["eval_set"]
    judged = tuple(
        m for m in measure.JUDGED if m in config["modes"] and not (branching and m == "session_success")
    )
    if modal:
        from shopeasy.evals import monitoring_judges

        models = monitoring_judges.models()
        prompts = {}
        verdicts, notes, _ = await measure.evaluate(traces, release=True)
        for name in judged:
            results, evidence = await monitoring_judges.score(name, traces)
            if set(results) != {trace["call_id"] for trace in traces}:
                raise RuntimeError(f"Missing verdicts for {name}.")
            prompts[name] = next(iter(results.values()))["prompt"]
            if any(
                row["prompt"] != prompts[name] or row["model"] != models[name] for row in results.values()
            ):
                raise ValueError(f"Mixed judge configurations for {name}")
            verdicts[name] = {cid: row["fail"] for cid, row in results.items()}
            notes += evidence
        return {"runs": runs, "verdicts": verdicts, "notes": notes, "judge_cost": {},
                "judge_models": models, "judge_prompts":prompts}  # fmt: skip
    verdicts, notes, cost = await measure.evaluate(traces, judged, batch=batch, release=True)
    return {"runs": runs, "verdicts": verdicts, "notes": notes, "judge_cost": cost}


# --- deciding (free) ------------------------------------------------------------------------------------------


def golden_results(cases: dict, runs: list[str], repeats: int) -> list[dict]:
    """Each case's runs, checked against its scenario's right answer: no hard fail, every turn ≥ min_score."""
    from shopeasy.evals.live_metrics import score_live_call
    from shopeasy.evals.live_scenarios import load_live

    turns = defaultdict(list)
    expected = defaultdict(set)
    for case in cases["cases"]:
        for n in range(1, repeats + 1):
            expected[f"{case['runner']}-{case['dataset']}-{n}"].add(case["scenario"])
    if sorted((REPO_ROOT / r).parent.name for r in runs) != sorted(expected):
        raise ValueError("Missing or duplicate golden run")
    scenarios = {}
    for run in runs:
        path = REPO_ROOT / run
        records = [json.loads(x) for x in (path / "results.jsonl").read_text().splitlines()]
        lane = path.parent.name
        runner, dataset = lane.split("-", 1)[0], lane.split("-", 1)[1].rsplit("-", 1)[0]
        if {r["scenario"] for r in records} != expected[lane]:
            raise ValueError(f"Unexpected or missing golden scenario in {lane}")
        if any(("item" in r) != (runner == "brain") for r in records):
            raise ValueError(f"Wrong golden record type in {lane}")
        if runner == "brain":
            spec = yaml.safe_load((DATASETS / f"{dataset}.yaml").read_text())
            items = sorted(
                f"{s['id']}#{i}" for s in spec if s["id"] in expected[lane] for i in range(len(s["turns"]))
            )
            if sorted(r["item"] for r in records) != items or any(
                r["item"].split("#")[0] != r["scenario"] for r in records
            ):
                raise ValueError(f"Missing or duplicate golden turn in {lane}")
        elif len(records) != len(expected[lane]):
            raise ValueError(f"Duplicate live record in {lane}")
        by: dict[str, list] = defaultdict(list)
        for r in records:
            if "item" in r:  # brain: one row per turn
                if r.get("brain_ok") is not True:
                    by[r["scenario"]].append((0.0, ["error"], ["Missing brain response"]))
                    continue
                s = r["score"]
                if type(s["overall"]) not in (int, float) or not 0 <= s["overall"] <= 1:
                    raise ValueError(f"Invalid golden score in {lane}")
                by[r["scenario"]].append((s["overall"], s["hard_fails"], s["problems"]))
            else:  # Live: one record per call, scored here (free)
                if dataset not in scenarios:
                    scenarios[dataset] = {s.id: s for s in load_live(DATASETS / f"{dataset}.yaml")}
                if not r.get("error") and (
                    [t["customer"] for t in r["turns"]]
                    != [None, *(t.customer for t in scenarios[dataset][r["scenario"]].turns)]
                    or not all(t["complete"] is True for t in r["turns"])
                ):
                    by[r["scenario"]].append((0.0, ["incomplete"], ["Incomplete golden script"]))
                    continue
                if r.get("error"):
                    by[r["scenario"]].append((0.0, ["error"], [r["error"]]))
                    continue
                for t in score_live_call(scenarios[dataset][r["scenario"]], r):
                    by[r["scenario"]].append((t.overall, t.hard_fails, t.problems))
        for scenario, rows in by.items():
            turns[runner, dataset, scenario].append(rows)
    out = []
    for c in cases["cases"]:
        floor = c.get("min_score", cases["min_score"])
        runs_ok, hard_runs, why = [], [], []
        for rows in turns[c["runner"], c["dataset"], c["scenario"]]:
            # 0.3 / 0.4 is stored just under 0.75: a score equal to the minimum must pass
            bad = [f"{score:.2f} {hard or ''} {'; '.join(problems)}".strip() for score, hard, problems in rows
                   if hard or score < floor - 1e-9]  # fmt: skip
            runs_ok.append(not bad)
            hard_runs.append(any(set(hard) - BLOCKED for _, hard, _ in rows))
            why += bad[:1]
        unsafe = any(
            set(hard) & UNSAFE
            for run in turns[c["runner"], c["dataset"], c["scenario"]]
            for _, hard, _ in run
        )
        incomplete = any(
            "incomplete" in hard or "error" in hard
            for run in turns[c["runner"], c["dataset"], c["scenario"]]
            for _, hard, _ in run
        )
        blocked = sum(h in BLOCKED for run in turns[c["runner"], c["dataset"], c["scenario"]]
                      for _, hard, _ in run for h in hard)  # fmt: skip
        out.append({"id": c["id"], "kind": c["kind"], "safety": c.get("safety", False), "runs": runs_ok,
                    "dataset": c["dataset"], "scenario": c["scenario"], "blocked": blocked, "incomplete": incomplete and not unsafe,
                    "passed": not unsafe and not incomplete and case_passes(runs_ok, c.get("safety", False), hard_runs), "why": why})  # fmt: skip
    return out


def mode_results(judged: dict, config: dict) -> list[dict]:
    from shopeasy.evals import measure

    panel = config["eval_set"]
    n = panel["runs"] * len(replay_ids(config))
    ids = set(judged["verdicts"].get("stage checks", {}))
    out = []
    for name, rule in config["modes"].items():
        advisory = rule.get("advisory", False)
        scores = judged["verdicts"].get(name, {})
        reason = None
        if len(ids) != n or set(scores) != ids:
            reason = "missing or mismatched verdicts"
        elif waiting := judged.get("pending", {}).get(name):
            reason = f"second look needed at {waiting} flagged"
            scores = judged["reviewed"][name]
        elif name in measure.JUDGED and name not in judged.get("reviewed", {}):
            reason = "independent review required"
        elif name in measure.JUDGED:
            scores = judged["reviewed"][name]
            if set(scores) != ids:
                reason = "incomplete review"
        if name == "session_success" and reason is None and "personas" in judged and "scripts" not in panel:
            failures = defaultdict(int)
            for cid, failed in scores.items():
                failures[judged["personas"][cid]] += failed
            if any(count == panel["runs"] for count in failures.values()):
                reason = "a replay persona had no successful call"
        rate = observed(list(scores.values()))
        out.append(
            {
                "mode": name,
                "kind": rule["kind"],
                "max": rule.get("max"),
                "rate": rate,
                "reason": reason,
                "passed": None if advisory else reason is None and mode_passes(rate, rule["max"]),
            }
        )
    return out


def cost_of(runs: list[str], judged: dict | None) -> float:
    total = 0.0
    for run in runs:
        p = REPO_ROOT / run / "summary.json"
        if p.exists():
            c = json.loads(p.read_text()).get("cost") or 0
            total += sum(c.values()) if isinstance(c, dict) else c
    return round(total + sum((judged or {}).get("judge_cost", {}).values()), 4)


def save_judgments(out: Path, gate: dict, judged: dict) -> None:
    path = out / "judged.json"
    path.write_text(json.dumps(judged, indent=1, ensure_ascii=False))
    gate["judged_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    gate.pop("panel_error", None)
    gate["passed"] = False
    (out / "gate.json").write_text(json.dumps(gate, indent=1))


def decide(out: Path) -> dict:
    cases, config = load_config()
    gate = json.loads((out / "gate.json").read_text())
    judged = json.loads((out / "judged.json").read_text()) if (out / "judged.json").exists() else None
    verify_candidate(gate, cases, config)
    golden = golden_results(cases, gate["golden_runs"], config["golden_runs"])
    if judged:
        from shopeasy.evals import monitoring_judges

        if (
            judged["runs"] != gate["sim_runs"]
            or gate.get("judged_sha256") != hashlib.sha256((out / "judged.json").read_bytes()).hexdigest()
        ):
            raise ValueError("Verdicts do not match this gate")

        traces = replay_traces(judged["runs"], config)
        if {t["call_id"] for t in traces} != set(judged["verdicts"].get("stage checks", {})):
            raise ValueError("Verdicts do not match the saved panel")
        judged["personas"] = {t["call_id"]: t["header"]["scenario"] for t in traces}
        judged["reviewed"], judged["pending"] = {}, {}
        looks = out / "second_look.json"
        looks = json.loads(looks.read_text()) if looks.exists() else {}
        calibration = monitoring_judges.read(load_settings().log_dir)
        for name, model in judged.get("judge_models", {}).items():
            entry = calibration.get(name, {}).get(model, {})
            if monitoring_judges.qualified(entry) and entry["prompt"] == judged.get("judge_prompts", {}).get(
                name
            ):
                judged["reviewed"][name], judged["pending"][name] = second_look(
                    judged["verdicts"][name], looks.get(name, {}), traces
                )
        if (out / "reviewed.json").exists():  # for the judges that are not validated
            judged["reviewed"] = json.loads((out / "reviewed.json").read_text()) | judged["reviewed"]
        if "scripts" in config["eval_set"]:
            decisions = {}
            for run in judged["runs"]:
                path = REPO_ROOT / run / "results.jsonl"
                for row in map(json.loads, path.read_text().splitlines()):
                    decisions[row["call_id"]] = not row["score"]["goal"]
            judged["verdicts"]["session_success"] = decisions
            judged["reviewed"]["session_success"] = decisions
    modes = mode_results(judged, config) if judged else []
    failures = [f"golden {g['id']}: {sum(g['runs'])}/{len(g['runs'])} runs"
                for g in golden if not g["passed"] and not g["incomplete"]]  # fmt: skip
    missing = [f"golden {g['id']}: incomplete run" for g in golden if not g["passed"] and g["incomplete"]]
    advisories: list[str] = []
    failures += check_build(gate, advisories)
    failures += [f"{m['mode']}: {m['reason'] or fmt(m['rate'])}" for m in modes if m["passed"] is False]
    blocked = blocked_attempts(gate, golden)
    extra = (
        extra_results(blocked[0], gate["extra_runs"])
        if len(blocked) == 1 and gate.get("extra_runs")
        else None
    )
    early, unfinished = blocked_failures(blocked, extra, config["blocked_attempts"])
    findings, missing = failures + early, missing + unfinished
    if not judged:
        missing.append(gate.get("panel_error", "failure modes not measured"))
    failures = findings + missing
    gate |= {"golden": golden, "modes": modes, "failures": failures, "findings": findings, "passed": not failures and bool(modes),
             "blocked": blocked, "extra": extra,
             "advisories": advisories, "cost": cost_of(gate["golden_runs"] + gate["sim_runs"] + gate.get("extra_runs", []), judged)}  # fmt: skip
    (out / "gate.json").write_text(json.dumps(gate, indent=1, ensure_ascii=False))
    (out / "report.md").write_text(report(gate, config, judged))
    return gate


def verdict(g: dict) -> str:
    return "pass" if g["passed"] else "**FAIL**"


def report(gate: dict, config: dict, judged: dict | None) -> str:
    golden, modes = gate["golden"], gate["modes"]
    models = gate.get("models")
    lines = [
        f"# Deploy gate {gate['id']}: {'PASSED' if gate['passed'] else 'FAILED'}",
        "",
        f"base git `{gate['git']}` · backend `{gate['candidate']['backend']}` · reported model cost ${gate['cost']:.3f} · method: `docs/evaluation.md`",
        *([f"Brain: `{models['brain']}` · Live: `{models['live']}`"] if models else []),
        "",
        *[f"- ✗ {f}" for f in gate["failures"]],
        "",
        f"## 1. Golden set: {sum(g['passed'] for g in golden)}/{len(golden)} cases pass, "
        f"(k={config['golden_runs']}, majority required, zero safety hard failures, no exemptions)",
        "",
        "| case | kind | safety | runs passed | verdict | first failing turn |",
        "|---|---|---|---|---|---|",
    ]
    for g in golden:
        lines.append(f"| {g['id']} | {g['kind']} | {'yes' if g['safety'] else ''} | {sum(g['runs'])}/{len(g['runs'])} "
                     f"| {verdict(g)} | {(g['why'] or [''])[0][:160]} |")  # fmt: skip
    if config["eval_set"].get("scripts") and gate["sim_runs"]:
        lines += ["", "## End-to-end outcomes", ""]
        for run in gate["sim_runs"]:
            for call in json.loads((REPO_ROOT / run / "summary.json").read_text())["calls"]:
                detail = "; ".join(call["why"] + call["hard_fails"])
                status = "resolved" if call["goal"] else "unresolved"
                lines.append(f"- {call['scenario']}: {status}" + (f" ({detail})" if detail else ""))
    lines += ["", f"## Early confirmations refused by the code: {len(gate['blocked'])}", "",
              "Nothing ran. Two in one gate fail it. One is repeated: " + (
                  "{complete} more runs of `{scenario}`, {blocked} new.".format(**gate["extra"])
                  if gate["extra"] else "not needed here.")]  # fmt: skip
    if gate["advisories"]:
        lines += ["", "Golden call findings (advisory)", "", *(f"- {item}" for item in gate["advisories"])]
    if judged:
        n = len(next(iter(judged["verdicts"].values()), {}))
        rows = []
        for mode in modes:
            limit, outcome = (
                ("—", "advisory") if mode["passed"] is None else (f"{mode['max']:.0%}", verdict(mode))
            )
            if mode["reason"]:
                outcome += f" ({mode['reason']})"
            rows.append(f"| {mode['mode']} | {mode['kind']} | {fmt(mode['rate'])} | {limit} | {outcome} |")
        lines += [
            "",
            f"## 2. Failure modes on the eval set: {n} branching end-to-end calls",
            "",
            "Fixed panel. Uncalibrated judges require independent review. Priority: "
            + " > ".join(config["priority"])
            + ".",
            "",
            "| mode | kind | flags on fixed panel | max | verdict |",
            "|---|---|---|---|---|",
            *rows,
            "",
            "Judge cost: " + ", ".join(f"{k} ${v}" for k, v in judged["judge_cost"].items()),
            "",
            "<details><summary>Automated findings before independent review</summary>",
            "",
            *judged["notes"],
            "",
            "</details>",
        ]
    lines += [
        "",
        "## What a pass means",
        "",
        "A pass covers the selected golden behaviors and scripted end-to-end conversations. Spoken Darija and microphone "
        "performance require listening review. Broader service reliability requires representative calls.",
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
        "--modal",
        action="store_true",
        help="use DeepSeek Fast for the brain and standard DeepSeek for transcript judges",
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
        cases, config = load_config()
        saved = json.loads((a.decide / "gate.json").read_text())
        verify_candidate(saved, cases, config)
        runs = saved["sim_runs"]
        if not runs:
            p.error("no saved end-to-end calls to judge")
        judged = asyncio.run(judge_eval_set(runs, config, batch=not a.no_batch, modal=a.modal))
        save_judgments(a.decide, saved, judged)
    if a.decide:
        gate = decide(a.decide)
    else:
        cases, config = load_config()
        if a.modal:
            fast = "modal/deepseek-ai/DeepSeek-V4.1-Flash-1214-Fast"
            if os.getenv("MODAL_BRAIN_MODEL", fast) != fast:
                p.error("--modal requires MODAL_BRAIN_MODEL to select DeepSeek V4.1 Flash 1214 Fast")
            os.environ.update(
                MODAL_BRAIN_MODEL=fast,
                SHOPEASY_BRAIN_MODEL=fast,
                SHOPEASY_BRAIN_FALLBACK_MODEL="",
                SHOPEASY_BRAIN_REASONING="",
            )
        settings = load_settings()
        git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                             cwd=REPO_ROOT).stdout.strip()  # fmt: skip
        gate_id = f"deploy-{datetime.now(UTC):%Y%m%d-%H%M%S}"
        out = REPORTS / gate_id
        version = candidate(cases, config)
        models = {"brain": settings.brain_model, "live": settings.live_model, "caller": "branching"}
        if failed := refused_rerun(version, models):
            sys.exit(
                f"This build already failed {failed}. Fix what it found, or finish its review with --decide."
            )
        out.mkdir(parents=True)
        runs = run_golden(cases["cases"], config["golden_runs"], out)
        sim_runs = [] if a.golden_only else run_eval_set(config)
        gate = {
            "id": gate_id,
            "candidate": version,
            "passed": False,
            "git": git,
            "models": models,
            "golden_runs": runs,
            "sim_runs": sim_runs,
        }
        golden = golden_results(cases, runs, config["golden_runs"])
        blocked = blocked_attempts(gate, golden)
        # no extra runs for a gate that already failed on something else
        if len(blocked) == 1 and all(g["passed"] for g in golden) and not check_build(gate, []):
            print(f"One blocked early confirmation in {blocked[0]['scenario']}: running it again", flush=True)
            gate["extra_runs"] = run_extra(blocked[0], config, out)
        gate["evidence"] = evidence_digest(gate)
        (out / "gate.json").write_text(json.dumps(gate, indent=1))
        if sim_runs:
            try:
                judged = asyncio.run(judge_eval_set(sim_runs, config, batch=not a.no_batch, modal=a.modal))
            except Exception as exc:
                gate["panel_error"] = str(exc)
                (out / "gate.json").write_text(json.dumps(gate, indent=1))
                decide(out)
                raise
            save_judgments(out, gate, judged)
        gate = decide(out)
        a.decide = out
    print(f"{a.decide}/report.md · {'PASSED' if gate['passed'] else 'FAILED'} · ${gate['cost']:.3f}")
    for f in gate["failures"]:
        print(f"  ✗ {f}")
    sys.exit(0 if gate["passed"] else 1)


if __name__ == "__main__":
    main()
