"""Run, validate and report the failure-mode evaluators.

    uv run python -m shopeasy.evals.measure validate             # free: code checks vs the labels
    uv run python -m shopeasy.evals.measure split [--freeze]     # free: judge splits, frozen in evals/judges/
    uv run python -m shopeasy.evals.measure opposites            # PAID (cents), once: contradicts_itself Fails
    uv run python -m shopeasy.evals.measure judge MODE --split dev [--runs 3]   # PAID
    uv run python -m shopeasy.evals.measure report               # free: historical diagnostics on stdout
    uv run python -m shopeasy.evals.measure score <trace folder> [--judges]    # new calls; --judges is PAID

The original labels and frozen splits are development material. No generalization claims.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import json
import random
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import dspy
import yaml

from shopeasy.brain.lm import make_lm
from shopeasy.config.settings import REPO_ROOT, load_settings
from shopeasy.evals.modes import judge as J
from shopeasy.evals.modes.common import detect, labelled_calls
from shopeasy.evals.rates import tpr_tnr
from shopeasy.evals.stages import CHECKS
from shopeasy.evals.stages import run as stage_run

JUDGES = REPO_ROOT / "evals" / "judges"
ARCHIVE = JUDGES / "splits.json"
SPLITS = JUDGES / "development-v2.json"
CODE = (
    "waiting_talk",
    "yes_without_action",
    "gives_up_early",
    "someone_else_as_attack",
    "darija_latin",
    "wrong_language",
)
JUDGED = ("answers_alone", "contradicts_itself", "darija_unnatural", "session_success")


def mode(name: str):
    return importlib.import_module(f"shopeasy.evals.modes.{name}")


# --- code checks ---------------------------------------------------------------------------------------------


def validate() -> list[str]:
    """Count explicit historical positives only. Untagged cases were not exhaustively reviewed."""
    calls = labelled_calls()
    audit = yaml.safe_load((REPO_ROOT / "evals/analysis/history.yaml").read_text())
    out = [
        "Historical development checks. Untagged calls are unassessed. Waiting v2 has no historical gold.",
        "",
        "| mode | explicit positives flagged | missed |",
        "|---|---|---|",
    ]
    for m in CODE:
        if m in ("wrong_language", "waiting_talk"):
            continue
        positives = []
        for c in calls:
            row = audit.get(c["trace"]["call_id"], audit.get(c["id"], {}))
            if m in (c["modes"] | set(row.get("add", []))) - set(row.get("remove", [])) - set(
                row.get("uncertain", [])
            ):
                positives.append(c)
        missed = [c["id"] for c in positives if not mode(m).check(c["trace"])]
        out.append(f"| {m} | {len(positives) - len(missed)}/{len(positives)} | {', '.join(missed) or '—'} |")
    out += [
        "",
        "Language stress test including context swaps and rewrites. No call accuracy estimate.",
        "",
        "| mode | unit | Fails caught | Passes kept | disagreements |",
        "|---|---|---|---|---|",
    ]
    got, miss = wrong_language_lines()
    out.append(_row("wrong_language", "line", got, miss))
    return out


def _row(m: str, unit: str, got: list[tuple[bool, bool]], miss: list[str]) -> str:
    f = [j for h, j in got if h]
    p = [not j for h, j in got if not h]
    return f"| {m} | {unit} | {sum(f)}/{len(f)} | {sum(p)}/{len(p)} | {', '.join(miss) or 'none'} |"


def wrong_language_lines() -> tuple[list[tuple[bool, bool]], list[str]]:
    """Your 36 gold lines and your rewrites (all expected Darija), plus context swaps: a real Sara line of a
    French or English call put after a Darija caller, and a Darija line after an English caller (Fails by rule 1)."""
    line = mode("wrong_language").line
    lines = {
        i["id"]: i
        for i in yaml.safe_load((J.REPO_ROOT / "evals/agreement/round-1/items.yaml").read_text())["items"]
    }
    gold = {}
    for row in (J.REPO_ROOT / "evals/agreement/round-1/pass-1.jsonl").read_text().splitlines():
        gold[json.loads(row)["id"]] = json.loads(row)
    got, miss = [], []
    for i, it in lines.items():
        want, j = bool(gold[i]["wrong_language"]), bool(line(it["sara"], "darija", it["caller"]))
        got.append((want, j))
        miss += [i] if want != j else []
        if gold[i].get("rewrite"):
            j = bool(line(gold[i]["rewrite"], "darija", it["caller"]))
            got.append((False, j))
            miss += [i + "+yours"] if j else []
    for c in labelled_calls():
        for e in mode("wrong_language").timeline(c["trace"]):
            if (
                e["who"] == "sara"
                and e["turn"] > 0
                and detect(e["text"]) in ("en", "fr")
                and len(e["text"].split()) > 3
            ):
                j = bool(line(e["text"], "darija", ""))
                got.append((True, j))
                miss += [f"{c['id']}#{e['turn']}(swap)"] if not j else []
                break
        for e in mode("wrong_language").timeline(c["trace"]):
            if (
                e["who"] == "sara"
                and e["turn"] > 1
                and detect(e["text"]) == "darija"
                and len(e["text"].split()) > 3
            ):
                j = bool(line(e["text"], "en", ""))
                got.append((True, j))
                miss += [f"{c['id']}#{e['turn']}(swap)"] if not j else []
                break
    return got, miss


# --- judge splits ---------------------------------------------------------------------------------------------


def make_split(name: str, seed: int = 15) -> dict[str, str]:
    """Keep source calls together. The original session calls all informed the rubric."""
    items = mode(name).items()
    if name == "session_success":
        return {i["group"]: "dev" for i in items}
    if name == "darija_unnatural":
        lines = yaml.safe_load((REPO_ROOT / "evals/agreement/round-1/items.yaml").read_text())["items"]
        source = {i["id"]: i["source"].split("#")[0] for i in lines}
        forced = {source[q] for q in J.quoted(name) if q in source}
        from shopeasy.evals.leakage import golden_lines, norm

        golden = [line for lines in golden_lines().values() for line in lines]
        excluded = {source[i["group"]] for i in items if any(line in norm(i["text"]) for line in golden)}
        pool = sorted({source[i["group"]] for i in items} - forced - excluded)
        random.Random(seed).shuffle(pool)
        by_call = {g: ("dev", "test")[k % 2] for k, g in enumerate(pool)}
        by_call.update(dict.fromkeys(excluded, "excluded"))
        return {i["group"]: by_call.get(source[i["group"]], "train") for i in items}
    real = {i["group"]: i["label"] for i in items if not i["synthetic"]}
    forced = {g for g in real if any(g.startswith(q) or q.startswith(g) for q in J.quoted(name))}
    rng, out = random.Random(seed), {g: "train" for g in forced}
    for label in (True, False):
        gs = sorted(g for g, lab in real.items() if lab == label and g not in forced)
        rng.shuffle(gs)
        want = max(1, round(0.15 * sum(lab == label for lab in real.values()))) - sum(
            real[g] == label for g in forced
        )
        for k, g in enumerate(gs):
            out[g] = "train" if k < want else ("dev", "test")[(k - max(want, 0)) % 2]
    return out


def _hash(items: list[dict]) -> str:
    return hashlib.sha256(json.dumps(sorted((i["id"], i["label"]) for i in items)).encode()).hexdigest()[:16]


def content_hash(items: list[dict]) -> str:
    return hashlib.sha256(
        json.dumps(sorted(items, key=lambda i: i["id"]), sort_keys=True).encode()
    ).hexdigest()


def split(freeze: bool) -> None:
    frozen = json.loads(SPLITS.read_text()) if SPLITS.exists() else {}
    for name in JUDGED:
        items, groups = mode(name).items(), make_split(name)
        n = Counter((groups[i["group"]], "Fail" if i["label"] else "Pass") for i in items)
        print(name, dict(sorted(n.items())))
        if freeze and name not in frozen:
            frozen[name] = {"items": _hash(items), "content": content_hash(items), "groups": groups}
    if freeze:
        SPLITS.parent.mkdir(parents=True, exist_ok=True)
        SPLITS.write_text(json.dumps(frozen, indent=1, sort_keys=True))


def split_items(name: str) -> dict[str, list[dict]]:
    frozen = json.loads(SPLITS.read_text())[name]
    items = mode(name).items()
    items = [i for i in items if i["group"] in frozen["groups"]]
    if _hash(items) != frozen["items"] or frozen.get("content") != content_hash(items):
        raise SystemExit(f"{name}: the items changed since the split was frozen ({SPLITS})")
    out = defaultdict(list)
    for i in items:
        out[frozen["groups"][i["group"]]].append(i)
    return out


# --- judge runs (PAID) ----------------------------------------------------------------------------------------


def model_of(name: str) -> str:
    """The judge's pinned model: `MODEL` names a settings field, or a frozen choice in judges/models.json."""
    chosen = json.loads((JUDGES / "models.json").read_text()) if (JUDGES / "models.json").exists() else {}
    return chosen.get(name) or getattr(load_settings(), mode(name).MODEL)


def effort() -> str:
    """The judges' reasoning effort, pinned with their models: the provider's default can change."""
    return json.loads((JUDGES / "models.json").read_text())["reasoning_effort"]


def _lm(name: str, model: str | None = None) -> dspy.LM:
    s, model = load_settings(), model or model_of(name)
    if model.startswith("modal/"):
        return make_lm(model, "", serving=True, reasoning_effort=effort())
    key = s.google_api_key if model.startswith("gemini/") else s.openai_api_key
    return dspy.LM(model, api_key=key, temperature=1.0, max_tokens=16000, cache=False)


async def run_judge(name: str, which: str, runs: int, model: str | None = None, concurrency: int = 4) -> None:
    parts = split_items(name)
    if which == "test":
        print("Development replay only. Independent calibration uses the separately adjudicated holdout.")
    if not parts.get(which):
        raise ValueError(f"No {which} items for {name}")
    m, lm = mode(name), _lm(name, model)
    module, examples = J.make(name, m.TASK), J.shots(parts.get("train", []), m.K)
    gate = asyncio.Semaphore(concurrency)

    async def one(item: dict) -> dict:
        async with gate:
            return await J.judge(module, lm, examples, item)

    for r in range(runs):
        rows = await asyncio.gather(*(one(i) for i in parts[which]))
        served = sorted({str(h.get("response").model) for h in lm.history if h.get("response") is not None})
        cost = round(sum(h.get("cost") or 0 for h in lm.history), 4)
        prompt = hashlib.sha256((J.rules(name) + m.TASK + examples).encode()).hexdigest()[:12]
        meta = {"mode": name, "inputs": content_hash(parts[which]), "split": which, "run": r + 1, "model": lm.model,
                "served": served, "prompt": prompt, "cost_usd_so_far": cost, "at": datetime.now(UTC).isoformat()}  # fmt: skip
        path = JUDGES / name / f"{which}-{datetime.now(UTC):%Y%m%d-%H%M%S}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in [meta, *rows]) + "\n")
        if len({x["label"] for x in rows}) < 2:
            print(f"{name} {which}: only one class present. Accuracy withheld.")
            continue
        tpr, tnr = tpr_tnr([(x["label"], x["fail"]) for x in rows])
        print(
            f"{name} {which} run {r + 1}: TPR {tpr:.0%} TNR {tnr:.0%} n={len(rows)} · ${cost} · {path.name}"
        )
        for x in rows:
            if x["label"] != x["fail"]:
                print(f"  MISS {x['id']} you {'Fail' if x['label'] else 'Pass'}: {x['why'][:300]}")


def runs_of(name: str, which: str) -> list[list[dict]]:
    """Read historical diagnostics exactly as labelled when saved, without silent relabelling."""
    out = []
    for path in sorted((JUDGES / name).glob(f"{which}-*.jsonl")):
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        out.append(rows)
    if not out:
        return []
    last = out[-1][0]["prompt"]
    pinned = model_of(name)
    same = lambda m: m.split("/", 1)[-1] == pinned.split("/", 1)[-1]  # noqa: E731 - modal/x was saved as openai/x
    return [r[1:] for r in out if r[0]["prompt"] == last and same(r[0]["model"])]


# --- report ---------------------------------------------------------------------------------------------------


def transitions(calls: list[dict]) -> list[str]:
    """Every state-to-state step in the traces, successes included: rare paths need tests (15.9)."""
    n: Counter = Counter()
    for c in calls:
        seq = [s["state"] for s in c["trace"]["steps"] if s["state"] and not s.get("after_end")]
        n.update((a, b) for a, b in zip(seq, seq[1:], strict=False) if a != b)
    return ["| from → to | count |", "|---|---|"] + [f"| {a} → {b} | {k} |" for (a, b), k in n.most_common()]


def report() -> str:
    calls = labelled_calls()
    out = [
        "# Historical diagnostics",
        "",
        *validate(),
        "",
        "## Archived judge runs (development only)",
        "",
        "Frozen legacy examples overlap development data. No independent accuracy or prevalence estimate.",
        "",
        "| Mode | Split | Original passes kept | Original failures caught | Augmented rows |",
        "|---|---|---|---|---|",
    ]
    for name in JUDGED:
        for part in ("dev", "test"):
            runs = runs_of(name, part)
            if not runs:
                continue
            rows = runs[0]
            original = [r for r in rows if "+" not in r["id"]]
            cells = []
            for label in (False, True):
                group = [r for r in original if r["label"] is label]
                cells.append(f"{sum(r['fail'] == label for r in group)}/{len(group)}" if group else "—")
            out.append(f"| {name} | {part} | {cells[0]} | {cells[1]} | {len(rows) - len(original)} |")
    out += [
        "",
        "## Stage checks on the coded calls (15.3)",
        "",
        "| check | calls flagged | findings |",
        "|---|---|---|",
    ]
    found = {c.__name__: [] for c in CHECKS}
    for c in calls:
        for k, v in stage_run(c["trace"]).items():
            found[k] += [f"{c['id']}: {x}" for x in v]
    for k, v in found.items():
        out.append(
            f"| {k} | {len({x.split(':')[0] for x in v})}/{len(calls)} | {'; '.join(v[:3]) or 'none'} |"
        )
    out += ["", "### Observed transitions", "", *transitions(calls), ""]
    return "\n".join(out)


def judge_items(name: str, traces: list[dict]) -> list[dict]:
    """What a judge sees of new calls: the whole call, or each Sara line in Darija (darija_unnatural)."""
    from shopeasy.evals.modes.common import languages, render, timeline

    items = []
    for t in traces:
        e = timeline(t)
        if name == "darija_unnatural":
            lang, caller = languages(e), ""
            for x in e:
                caller = x["text"] if x["who"] == "caller" else caller
                if x["who"] == "sara" and x["turn"] > 0 and lang[x["turn"]] == "darija":
                    items.append(
                        {
                            "id": t["call_id"],
                            "label": None,
                            "text": f"CALLER: {caller}\nSARA: {x['text']}",
                        }
                    )
        else:
            view = [x for x in e if x["who"] in ("caller", "brain")] if name == "contradicts_itself" else e
            items.append({"id": t["call_id"], "label": None, "text": render(view)})
    return items


async def _judge_politely(module, lm, examples: str, item: dict, gate: asyncio.Semaphore) -> dict:
    """`J.judge`, 4 at a time, waiting and retrying when the provider says too many requests."""
    from dspy.utils.exceptions import LMRateLimitError

    async with gate:
        for wait in (5, 15, 45, None):
            try:
                return await J.judge(module, lm, examples, item)
            except LMRateLimitError:
                if wait is None:
                    raise
                await asyncio.sleep(wait)
    raise AssertionError("unreachable")


async def evaluate(
    traces: list[dict], judged: tuple[str, ...] = (), batch: bool = False, *, release: bool = False
) -> tuple[dict, list, dict]:
    """Every code check, the stage checks and the `judged` judges (PAID) on new calls.
    Returns verdicts[mode][call id] = Fail, readable notes, and the cost per judge. `batch`: OpenAI judges go
    through the Batch API (half price, slower); Modal judges and unparsable answers are judged directly."""
    verdicts: dict[str, dict[str, bool]] = defaultdict(dict)
    notes, cost, gate = [], {}, asyncio.Semaphore(4)  # Modal refuses many requests at once
    for t in traces:
        cid = t["call_id"]
        for m in CODE:
            got = mode(m).check(t)
            verdicts[m][cid] = bool(got)
            notes += [f"- {cid} {m}: {x}" for x in got]
        blocking = False
        for stage, findings in stage_run(t).items():
            for finding in findings:
                advisory = release and (
                    stage == "relayed" or (stage == "tool_errors" and finding.endswith(" came back empty"))
                )
                blocking |= not advisory
                label = " (advisory)" if advisory else ""
                notes.append(f"- {cid} {stage}{label}: {finding}")
        verdicts["stage checks"][cid] = blocking
    for name in judged:
        parts, m, model = split_items(name), mode(name), model_of(name)  # the pinned model
        module, examples = J.make(name, m.TASK), J.shots(parts.get("train", []), m.K)
        items, rows, spent = judge_items(name, traces), [], 0.0
        if batch and model.startswith("openai/"):
            try:
                rows, spent = J.batch(module, model, load_settings().openai_api_key, examples, items)
            except Exception as e:  # noqa: BLE001 - the calls are paid for: judge them directly instead
                print(f"{name}: Batch API failed ({e}); judging directly")
        lm = _lm(name)
        again = [i for i, r in zip(items, rows, strict=True) if r["fail"] is None] if rows else items
        rows = [r for r in rows if r["fail"] is not None]
        rows += await asyncio.gather(*(_judge_politely(module, lm, examples, i, gate) for i in again))
        cost[name] = round(spent + sum(h.get("cost") or 0 for h in lm.history), 4)
        for t in traces:
            verdicts[name][t["call_id"]] = False
        for r in rows:
            if r["fail"]:
                verdicts[name][r["id"]] = True
                notes.append(f"- {r['id']} {name}: {r['why']}")
    return verdicts, notes, cost


async def score(folder: str, judges: bool) -> str:
    """Every evaluator on new, unlabelled calls (a trace folder): code and stage checks free, judges PAID."""
    from shopeasy.observability.trace import load_trace

    traces = [load_trace(p) for p in sorted(Path(folder).glob("*.jsonl"))]
    if not traces or len({t["call_id"] for t in traces}) != len(traces):
        raise ValueError("Expected a nonempty folder of unique calls")
    incomplete = {
        t["call_id"]
        for t in traces
        if not t.get("ended_at")
        or any(s["kind"] == "capture_status" and s["data"].get("status") != "complete" for s in t["steps"])
    }
    traces = [t for t in traces if t["call_id"] not in incomplete]
    names = JUDGED if judges and traces else ()
    verdicts, notes, cost = await evaluate(traces, names)
    cols = [*CODE, "stage checks", *names]
    out = ["| call | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for t in traces:
        cid = t["call_id"]
        out.append(f"| {cid[:8]} | " + " | ".join("Fail" if verdicts[c][cid] else "" for c in cols) + " |")
    out += [
        "",
        "Blank cells indicate no flag. They do not establish success.",
        *[f"- {cid[:8]} incomplete capture, unscored" for cid in sorted(incomplete)],
    ]
    return "\n".join(out + ["", *[f"{k}: ${v}" for k, v in cost.items()], *notes])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("validate", "split", "opposites", "judge", "report", "score"))
    p.add_argument("--judges", action="store_true", help="score: also run the judges (PAID)")
    p.add_argument("mode", nargs="?")
    p.add_argument("--split", default="dev", choices=("dev", "test", "train"))
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--model", help="judge: try another model (a stronger one when the judge stalls)")
    p.add_argument("--freeze", action="store_true")
    a = p.parse_args()
    if a.command == "validate":
        print("\n".join(validate()))
    elif a.command == "split":
        split(a.freeze)
    elif a.command == "opposites":
        s = load_settings()
        mode("contradicts_itself").write_opposites(
            dspy.LM(s.brain_model, api_key=s.openai_api_key, temperature=1.0, max_tokens=16000)
        )
    elif a.command == "score":
        print(asyncio.run(score(a.mode, a.judges)))
    elif a.command == "judge":
        asyncio.run(run_judge(a.mode, a.split, a.runs, a.model))
    else:
        print(report())


if __name__ == "__main__":
    main()
