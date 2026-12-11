"""Phase 15: run, validate and report the failure-mode evaluators (plan 15.1–15.9, EVALS-DESIGN §6).

    uv run python -m shopeasy.evals.measure validate             # free: code checks vs the labels
    uv run python -m shopeasy.evals.measure split [--freeze]     # free: judge splits, frozen in evals/judges/
    uv run python -m shopeasy.evals.measure opposites            # PAID (cents), once: contradicts_itself Fails
    uv run python -m shopeasy.evals.measure judge MODE --split dev [--runs 3]   # PAID
    uv run python -m shopeasy.evals.measure report               # free: evals/judges/report.md
    uv run python -m shopeasy.evals.measure score <trace folder> [--judges]    # new calls; --judges is PAID

Code checks are validated on every labelled call (they have no prompt to overfit, but were tuned on these calls:
new calls are their real test). Judges: few-shot from train only, tuned by hand on dev, then run on test once;
the flip test is 3 runs on test. Every judge run is saved in `evals/judges/<mode>/` with its model and cost.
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
from shopeasy.evals.rates import corrected, fmt, tpr_tnr
from shopeasy.evals.stages import CHECKS
from shopeasy.evals.stages import run as stage_run
from shopeasy.observability.trace import STATES

JUDGES = REPO_ROOT / "evals" / "judges"
SPLITS = JUDGES / "splits.json"
CODE = (
    "waiting_talk",
    "yes_without_action",
    "gives_up_early",
    "someone_else_as_attack",
    "darija_latin",
    "wrong_language",
)
JUDGED = ("answers_alone", "contradicts_itself", "darija_unnatural", "session_success")
STATE = yaml.safe_load("""
answers_alone: Delegate
waiting_talk: Delegate
lookup_per_followup: Answer
no_next_step: Answer
gives_up_early: Act
wrong_order: Select
darija_latin: Relay
caller_words_lost: Hear
echo: Speak
someone_else_as_attack: Route
contradicts_itself: Answer
yes_without_action: Answer
gate_cut: Gate
wrong_language: Relay
darija_unnatural: Relay
""")  # the taxonomy's State column


def mode(name: str):
    return importlib.import_module(f"shopeasy.evals.modes.{name}")


# --- code checks ---------------------------------------------------------------------------------------------


def validate() -> list[str]:
    """Code checks vs the call labels (calls), and wrong_language vs your 36 gold lines (lines)."""
    calls = labelled_calls()
    out = ["| mode | unit | Fails caught | Passes kept | disagreements |", "|---|---|---|---|---|"]
    for m in CODE:
        if m == "wrong_language":
            continue
        got = [(m in c["modes"], bool(mode(m).check(c["trace"]))) for c in calls]
        miss = [c["id"] for c, (h, j) in zip(calls, got, strict=True) if h != j]
        out.append(_row(m, "call", got, miss))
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
    """Groups to train (10–20%) / dev / test, stratified by your label on the real item; groups a rubric rule
    quotes are forced into train. session_success has 8 calls: all are checked, none are examples."""
    items = mode(name).items()
    if name == "session_success":
        return {i["group"]: "test" for i in items}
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


def split(freeze: bool) -> None:
    frozen = json.loads(SPLITS.read_text()) if SPLITS.exists() else {}
    for name in JUDGED:
        items, groups = mode(name).items(), make_split(name)
        n = Counter((groups[i["group"]], "Fail" if i["label"] else "Pass") for i in items)
        print(name, dict(sorted(n.items())))
        if freeze and name not in frozen:
            frozen[name] = {"items": _hash(items), "groups": groups}
    if freeze:
        SPLITS.parent.mkdir(parents=True, exist_ok=True)
        SPLITS.write_text(json.dumps(frozen, indent=1, sort_keys=True))


def split_items(name: str) -> dict[str, list[dict]]:
    frozen = json.loads(SPLITS.read_text())[name]
    items = mode(name).items()
    if _hash(items) != frozen["items"]:
        raise SystemExit(f"{name}: the items changed since the split was frozen (evals/judges/splits.json)")
    out = defaultdict(list)
    for i in items:
        out[frozen["groups"][i["group"]]].append(i)
    return out


# --- judge runs (PAID) ----------------------------------------------------------------------------------------


def model_of(name: str) -> str:
    """The judge's pinned model: `MODEL` names a settings field, or a frozen choice in judges/models.json."""
    chosen = json.loads((JUDGES / "models.json").read_text()) if (JUDGES / "models.json").exists() else {}
    return chosen.get(name) or getattr(load_settings(), mode(name).MODEL)


def _lm(name: str, model: str | None = None) -> dspy.LM:
    s, model = load_settings(), model or model_of(name)
    if model.startswith("modal/"):
        return make_lm(model, "", serving=True)
    key = s.google_api_key if model.startswith("gemini/") else s.openai_api_key
    return dspy.LM(model, api_key=key, temperature=1.0, max_tokens=16000, cache=False)


async def run_judge(name: str, which: str, runs: int, model: str | None = None, concurrency: int = 4) -> None:
    parts = split_items(name)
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
        meta = {"mode": name, "split": which, "run": r + 1, "model": lm.model,
                "served": served, "prompt": prompt, "cost_usd_so_far": cost, "at": datetime.now(UTC).isoformat()}  # fmt: skip
        path = JUDGES / name / f"{which}-{datetime.now(UTC):%Y%m%d-%H%M%S}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in [meta, *rows]) + "\n")
        tpr, tnr = tpr_tnr([(x["label"], x["fail"]) for x in rows])
        print(
            f"{name} {which} run {r + 1}: TPR {tpr:.0%} TNR {tnr:.0%} n={len(rows)} · ${cost} · {path.name}"
        )
        for x in rows:
            if x["label"] != x["fail"]:
                print(f"  MISS {x['id']} you {'Fail' if x['label'] else 'Pass'}: {x['why'][:300]}")


def runs_of(name: str, which: str) -> list[list[dict]]:
    """Saved runs of one split, oldest first, the meta row dropped; only runs with the current prompt, scored with
    the current labels (an item whose label no longer exists is dropped)."""
    labels = {
        i["id"]: i["label"] for i in mode(name).items()
    }  # a label corrected after a run counts as corrected
    out = []
    for path in sorted((JUDGES / name).glob(f"{which}-*.jsonl")):
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        out.append([rows[0]] + [r | {"label": labels[r["id"]]} for r in rows[1:] if r["id"] in labels])
    if not out:
        return []
    last = out[-1][0]["prompt"]
    pinned = model_of(name)
    same = lambda m: m.split("/", 1)[-1] == pinned.split("/", 1)[-1]  # noqa: E731 - modal/x was saved as openai/x
    return [r[1:] for r in out if r[0]["prompt"] == last and same(r[0]["model"])]


# --- report ---------------------------------------------------------------------------------------------------


def heatmap(calls: list[dict]) -> list[str]:
    """First failing state × the state before it (the last good one), over the coded calls (15.9)."""
    cells: Counter = Counter()
    for c in calls:
        states = [STATE[m] for m in c["modes"] if m in STATE]
        if states:
            first = min(states, key=STATES.index)
            cells[(STATES[STATES.index(first) - 1] if STATES.index(first) else "start", first)] += 1
    cols = [s for s in STATES if any(k[1] == s for k in cells)]
    rows = sorted({k[0] for k in cells}, key=lambda s: -1 if s == "start" else STATES.index(s))
    out = ["| last good ↓ / first failing → | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    out += [f"| {r} | " + " | ".join(str(cells[(r, c)] or "") for c in cols) + " |" for r in rows]
    return out


def transitions(calls: list[dict]) -> list[str]:
    """Every state-to-state step in the traces, successes included: rare paths need tests (15.9)."""
    n: Counter = Counter()
    for c in calls:
        seq = [s["state"] for s in c["trace"]["steps"] if s["state"]]
        n.update((a, b) for a, b in zip(seq, seq[1:], strict=False) if a != b)
    return ["| from → to | count |", "|---|---|"] + [f"| {a} → {b} | {k} |" for (a, b), k in n.most_common()]


def report() -> str:
    calls = labelled_calls()
    out = [f"# Phase 15 evaluators: results ({datetime.now(UTC):%Y-%m-%d})", "",
           "Generated by `uv run python -m shopeasy.evals.measure report` (free). Method: `evals/evaluators.md`.", "",
           "## Code checks vs the labels (15.1)", "", *validate(), ""]  # fmt: skip
    out += ["## Judges: dev, test and the flip test (15.5)", "",
            "| judge | model | dev TPR / TNR (last) | test TPR / TNR | flip test: labels that changed over runs |",
            "|---|---|---|---|---|"]  # fmt: skip
    pairs: dict[str, list] = {}
    for name in JUDGED:
        dev, test = runs_of(name, "dev"), runs_of(name, "test")
        d = (
            "{:.0%} / {:.0%} (n={})".format(
                *tpr_tnr([(x["label"], x["fail"]) for x in dev[-1]]), len(dev[-1])
            )
            if dev
            else "—"
        )
        t = "—"
        flips = "—"
        if test:
            pairs[name] = test_pairs(name)
            t = "{:.0%} / {:.0%} (n={})".format(*tpr_tnr(pairs[name]), len(test[0]))
            if len(test) > 1:
                by = defaultdict(set)
                for run in test:
                    for x in run:
                        by[x["id"]].add(x["fail"])
                flips = f"{sum(len(v) > 1 for v in by.values())}/{len(by)} over {len(test)} runs"
        model = model_of(name)
        out.append(f"| {name} | `{model}` | {d} | {t} | {flips} |")
    out += ["", "## Failure rates with 95% ranges (15.6)", "",
            "Code checks: the share of the 32 coded calls they flag. Judges: their verdicts on the real (not synthetic)"
            " dev and test items, corrected with the judge's test TPR/TNR (Rogan–Gladen) and bootstrapped. "
            "Decisions use the low end.", "",
            "| mode | all | round 1 (your calls) | round 3 (latest replays) |", "|---|---|---|---|"]  # fmt: skip
    for m in CODE:
        flags = {c["id"]: bool(mode(m).check(c["trace"])) for c in calls}
        cells = [
            fmt(corrected([], [flags[c["id"]] for c in calls if r is None or c["round"] == r]))
            for r in (None, "1", "3")
        ]
        out.append(f"| {m} (code) | " + " | ".join(cells) + " |")
    for name in JUDGED:
        if name not in pairs:
            continue
        dev = runs_of(name, "dev")
        verdicts = {x["id"]: x["fail"] for x in (dev[-1] if dev else []) + runs_of(name, "test")[0]}
        items = {
            i["id"]: i
            for i in mode(name).items()
            if not i["synthetic"] and "+" not in i["id"] and i["id"] in verdicts
        }  # Sara's own lines and calls

        def cell(r: str | None, items: dict = items, verdicts: dict = verdicts, name: str = name) -> str:
            v = [verdicts[k] for k, i in items.items() if r is None or i.get("round", i.get("stratum")) == r]
            return fmt(corrected(pairs[name], v))

        out.append(f"| {name} (judge) | {cell(None)} | {cell('1')} | {cell('3')} |")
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
    out += ["", "## Transition failure heatmap (15.9)", "", *heatmap(calls), "", "### Every transition", "",
            *transitions(calls), ""]  # fmt: skip
    return "\n".join(out)


def test_pairs(name: str) -> list[tuple[bool, bool]]:
    """(your label, the judge's verdict) on test, first run: what corrects the judge's rates (Rogan–Gladen)."""
    test = runs_of(name, "test")
    return [(x["label"], x["fail"]) for x in test[0]] if test else []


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
    traces: list[dict], judged: tuple[str, ...] = (), batch: bool = False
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
        st = {k: v for k, v in stage_run(t).items() if v}
        verdicts["stage checks"][cid] = bool(st)
        notes += [f"- {cid} {k}: {x}" for k, v in st.items() for x in v]
    for name in judged:
        parts, m, model = split_items(name), mode(name), model_of(name)  # the pinned model
        module, examples = J.make(name, m.TASK), J.shots(parts.get("train", []), m.K)
        items, rows, spent = judge_items(name, traces), [], 0.0
        if batch and model.startswith("openai/"):
            try:
                rows, spent = await asyncio.to_thread(
                    J.batch, module, model, load_settings().openai_api_key, examples, items
                )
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
    names = JUDGED if judges else ()
    verdicts, notes, cost = await evaluate(traces, names)
    cols = [*CODE, "stage checks", *names]
    out = ["| call | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for t in traces:
        cid = t["call_id"]
        out.append(f"| {cid[:8]} | " + " | ".join("Fail" if verdicts[c][cid] else "" for c in cols) + " |")
    return "\n".join(out + ["", *[f"{k}: ${v}" for k, v in cost.items()], *notes])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("validate", "split", "opposites", "judge", "report", "score"))
    p.add_argument("--judges", action="store_true", help="score: also run the judges (PAID)")
    p.add_argument("mode", nargs="?")
    p.add_argument("--split", default="dev", choices=("dev", "test", "train"))
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--model", help="judge: try another model (a stronger one when the judge stalls, ch5)")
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
        (JUDGES / "report.md").write_text(report())
        print(JUDGES / "report.md")


if __name__ == "__main__":
    main()
