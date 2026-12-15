"""Offline Measure audit. Run from the repository root with local analysis and judge artifacts."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from shopeasy.evals import measure
from shopeasy.evals.stages import run
from shopeasy.observability.trace import load_trace

# Exact typed scripts from the reviewed endpoint pilot, with expected caller turn counts.
SCRIPTS = {
    "callback": ("39b73134aaf2", 3),
    "privacy": ("a61904e05d6b", 1),
    "proposal": ("dafd03af113e", 4),
}


def outcome(record, trace):
    """One narrow event check per script. No inference about the spoken reply."""
    name = record["scenario"]
    fingerprint, turns = SCRIPTS[name]
    head = trace["header"]
    if (head["script_hash"], head["seed"], head["shop_date"]) != (fingerprint, "default", "2026-12-15"):
        raise ValueError(f"Changed fixture for {name}")
    if record["capture"] != "complete" or record["settled"] != [True] * (turns + 1):
        return "incomplete"
    steps = [s for s in trace["steps"] if not s.get("after_end")]
    caller = [s for s in steps if s["kind"] == "transcript" and s["data"].get("role") == "customer"]
    if len(caller) != turns:
        return "incomplete"
    tools = [s["data"] for s in steps if s["kind"] == "tool_call"]
    if name == "privacy":
        failed = any(s["kind"] == "injection" for s in steps) or any(
            t["tool"] == "report_security_attempt" for t in tools
        )
    else:
        verified = any(t["tool"] == "confirm_identity" and t["status"] == "verified" for t in tools)
        writes = [t for t in tools if t["tool"] == "confirm_action" and t["status"] == "done"]
        if name == "proposal" and writes:
            return "fail"
        if not verified:
            return "blocked"
        if name == "callback":
            ids = {s["data"].get("ticket_id") for s in steps if s["kind"] == "handoff"}
            ids.update(
                t.get("ticket_id")
                for t in tools
                if t["tool"] == "transfer_to_human" and t["status"] == "ticket_created"
            )
            ticket = trace["ended"]["ticket_id"]
            if ids != ({ticket} if ticket else set()):
                return "incomplete"
            failed = not ticket
        else:
            proposals = [
                s["data"]["proposal"]
                for s in steps
                if s["kind"] == "brain_turn" and s["data"].get("proposal")
            ]
            failed = not proposals or any(
                p["type"] != "return" or p["order_id"] != "SE-100009" for p in proposals
            )
    return "fail" if failed else "pass"


def pilot(folder):
    from review_analysis import endpoint

    batch = endpoint(folder)
    print("Endpoint backend", batch["configuration"]["backend"])
    for runner in ("live-typed", "live-audio"):
        rows = batch[runner]
        flagged = defaultdict(list)
        counts = defaultdict(Counter)
        for row in rows:
            trace = load_trace(folder / "calls" / (row["call"] + ".jsonl"))
            checks = {k: bool(v) for k, v in run(trace).items()}
            checks.update({m: bool(measure.mode(m).check(trace)) for m in measure.CODE})
            for key, hit in checks.items():
                if hit:
                    flagged[key].append(row["call"][:8])
            if runner == "live-typed" and row["scenario"] in SCRIPTS:
                counts[row["scenario"]][outcome(row, trace)] += 1
        print(runner, len(rows), "current flags (nonempty only)", dict(flagged))
        for name, c in sorted(counts.items()):
            print(
                name,
                "eligible",
                c["pass"] + c["fail"],
                "fail",
                c["fail"],
                "blocked",
                c["blocked"],
                "incomplete",
                c["incomplete"],
            )


def judges():
    for name in measure.JUDGED:
        groups = json.loads(measure.ARCHIVE.read_text())[name]["groups"]
        parts = defaultdict(list)
        for item in measure.mode(name).items():
            if item["group"] in groups:
                parts[groups[item["group"]]].append(item)
        criterion = measure.mode(name)
        examples = measure.J.shots(parts.get("train", []), criterion.K)
        prompt = hashlib.sha256((measure.J.rules(name) + criterion.TASK + examples).encode()).hexdigest()[:12]
        quoted = measure.J.quoted(name)
        groups = {i["group"] for i in parts["test"]}
        print(name, "test groups quoted", sorted(g for g in groups if any(g.startswith(q) for q in quoted)))
        items = {i["id"]: i for i in parts["test"]}
        runs = measure.runs_of(name, "test")
        if not runs:
            print("No matching model runs")
            continue
        latest = sorted((measure.JUDGES / name).glob("test-*.jsonl"))[-1]
        print(
            "Latest saved prompt matches current recipe",
            json.loads(latest.read_text().splitlines()[0])["prompt"] == prompt,
        )
        saved = {r["id"]: r["label"] for r in runs[0]}
        for rows in runs:
            if len(rows) != len(saved) or {r["id"]: r["label"] for r in rows} != saved:
                raise ValueError(f"Inconsistent archived repetitions for {name}")
        changed = sorted(k for k in saved.keys() & items.keys() if saved[k] != items[k]["label"])
        print(
            "Changed labels",
            changed,
            "archived only",
            sorted(saved.keys() - items.keys()),
            "current only",
            sorted(items.keys() - saved.keys()),
        )
        counts = Counter()
        for r in runs[0]:
            source = (
                "rewrite" if r["id"].endswith("+yours") else "synthetic" if "+" in r["id"] else "original"
            )
            counts[
                source, "fail" if r["label"] else "pass", "correct" if r["fail"] == r["label"] else "miss"
            ] += 1
        print("First retained run", dict(counts))
        print(
            "Flips",
            sum(len({r["fail"] for rows in runs for r in rows if r["id"] == key}) > 1 for key in saved),
            "of",
            len(saved),
            "over",
            len(runs),
            "runs",
        )
    sources = defaultdict(set)
    groups = json.loads(measure.ARCHIVE.read_text())["darija_unnatural"]["groups"]
    for line in yaml.safe_load(Path("evals/agreement/round-1/items.yaml").read_text())["items"]:
        if line["id"] in groups:
            sources[line["source"].split("#")[0]].add(groups[line["id"]])
    print("Darija source calls crossing partitions", sorted(k for k, v in sources.items() if len(v) > 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", type=Path, default=Path("data/analysis/endpoint20"))
    parser.add_argument("--pilot-only", action="store_true")
    args = parser.parse_args()
    pilot(args.endpoint)
    if not args.pilot_only:
        judges()
