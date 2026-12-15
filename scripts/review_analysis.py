"""Rebuild the local analysis review, excluding raw customer text and refusing mixed fresh runs."""

import argparse
import json
from pathlib import Path

import yaml
from shopeasy.observability.trace import STATES, load_trace


def require(condition, message):
    if not condition:
        raise ValueError(message)


def history():
    labels = yaml.safe_load(Path("evals/mode_labels.yaml").read_text())
    audit = yaml.safe_load(Path("evals/analysis/history.yaml").read_text())
    rows = []
    for item in labels["calls"]:
        path = Path(item["trace"])
        key = path.stem if path.stem.startswith("cli-") else path.stem[:8]
        note = audit.pop(key)
        lines = path.read_text().splitlines()
        for line in [note["first"], note.get("cause", [None, None])[1]]:
            if line is not None:
                require(0 < line <= len(lines) and json.loads(lines[line - 1])["call_id"] == path.stem, key)
        old = set(item["modes"])
        remove = set(note.get("remove", []))
        require(remove <= old, key)
        evidence = (old - remove | set(note.get("add", []))) - set(note.get("uncertain", []))
        if "focus" in note:
            require(note["focus"] in evidence and note["cause"][0] in STATES, key)
        rows.append(
            {
                "id": key,
                "round": item["round"],
                "source": "audit",
                "trace": str(path),
                "positive": sorted(evidence),
                **note,
            }
        )
    require(not audit, f"unmatched historical IDs {list(audit)}")
    return rows


def fresh(directories):
    audit = yaml.safe_load(Path("evals/analysis/fresh.yaml").read_text())
    notes = {k: (batch["backend"], v) for batch in audit.values() for k, v in batch["calls"].items()}
    group = None
    rows = []
    seen = set()
    for folder in directories:
        manifest = json.loads((folder / "manifest.json").read_text())
        for record in manifest["calls"]:
            key = record["call"]
            require(key not in seen, f"duplicate call {key}")
            seen.add(key)
            path = folder / "calls" / f"{key}.jsonl"
            trace = load_trace(path)
            head = trace["header"]
            versions = head["versions"]
            require(trace["call_id"] == key and trace["ended_at"] and head["schema"] == 2, key)
            require(
                manifest["backend"] == versions["backend"] and head["scenario"] == record["scenario"], key
            )
            identity = [
                versions,
                head["shop_date"],
                head["seed"],
                head["reasoning_effort"],
                trace["runner"],
                head.get("turn_timeout_s"),
            ]
            if group is None:
                group = identity
            require(group == identity, f"{key} mixed versions, date, seed or runner")
            allowed = {versions["live_model"], versions["brain_model"].removeprefix("modal/")}
            require(set(trace["totals"]["served_models"]) <= allowed, f"{key} unexpected served model")
            require(sum(e["kind"] == "capture_status" for e in trace["steps"]) == 1, key)
            note = None
            if key in notes:
                backend, note = notes[key]
                require(backend == versions["backend"] and note["goal"] == record["scenario"], key)
                require(note.get("capture", "complete") == record["capture"], key)
                evidence = set(note["evidence"]) | {note["first"]}
                require(
                    evidence - {None}
                    <= {step["line"] for step in trace["steps"]}
                    | {
                        i
                        for i, line in enumerate(path.read_text().splitlines(), 1)
                        if json.loads(line)["kind"] == "call_ended"
                    },
                    key,
                )
            lookups = {}
            attempts = set()
            for event in trace["steps"]:
                data = event["data"]
                kind = event["kind"]
                if kind == "lookup_started":
                    require(data["request_id"] not in lookups, key)
                    lookups[data["request_id"]] = event["turn"]
                if kind == "lookup_attempt":
                    attempts.add((data["request_id"], data["attempt"]))
                if kind in {"lookup_attempt", "brain_turn", "brain_step", "gate_flag"}:
                    require(
                        lookups[data["request_id"]] == event["turn"]
                        and (data["request_id"], data["attempt"]) in attempts,
                        key,
                    )
                if kind == "waiting_line":
                    require(data.get("text") and data.get("language") and data.get("delivery") == "sent", key)
                if kind == "capture_status":
                    require(data["status"] == record["capture"], key)
            rows.append(
                {
                    **record,
                    "review": note,
                    "trace": str(path),
                    "served": trace["totals"]["served_models"],
                    "lookup_count": len(lookups),
                    "attempt_count": len(attempts),
                }
            )
    return {"configuration": group, "calls": rows}


def endpoint(folder):
    """Verify a single live-handler pilot, reporting each input modality separately."""
    import wave

    manifest = json.loads((folder / "manifest.json").read_text())
    expected = {
        (n, i) for n in ("delivered", "callback", "proposal", "privacy", "refunds") for i in (1, 2, 3)
    }
    audio = {"cash", "sister", "cancel", "choice", "no-code"}
    expected.update((n, 1) for n in audio)
    review = yaml.safe_load(Path("evals/analysis/fresh.yaml").read_text())["E"]
    group, seen, scripts = None, set(), {}
    rows = {"live-typed": [], "live-audio": []}
    for record in manifest["calls"]:
        name = record["scenario"]
        pair = (name, record["repeat"])
        require(pair in expected, f"unexpected or duplicate scenario {pair}")
        expected.remove(pair)
        key = record.get("call")
        require(key and key not in seen, f"missing or duplicate capture {pair}")
        seen.add(key)
        trace = load_trace(folder / "calls" / f"{key}.jsonl")
        head = trace["header"]
        runner = "live-audio" if name in audio else "live-typed"
        require(trace["runner"] == runner and head["entry"] == "api.live", key)
        require((head["scenario"], head["repeat"]) == pair and trace["call_id"] == key, key)
        require(trace["ended_at"] and head["shop_date"] == manifest["shop_date"], key)
        versions = trace["versions"]
        require(versions["backend"] == manifest["backend"] and (group is None or group == versions), key)
        group = versions
        require(scripts.setdefault(name, head["script_hash"]) == head["script_hash"], key)
        note = review["calls"].get(key)
        if note:
            require(versions["backend"] == review["backend"] and pair == (note["goal"], note["repeat"]), key)
            lines = {e["line"] for e in trace["steps"]}
            lines.add(len((folder / "calls" / f"{key}.jsonl").read_text().splitlines()))
            require((set(note["evidence"]) | {note["first"]}) - {None} <= lines, key)
        require(trace["audio"], key)
        audio_file = key + ".wav"  # privacy masking can alter the filename inside the audio_saved event
        with wave.open(str(folder / "audio" / audio_file)) as recording:
            require(
                recording.getnchannels() == 2
                and recording.getframerate() == 16000
                and recording.getnframes() > 0,
                key,
            )
        require((record["capture"] == "complete") == all(record["settled"]), key)
        rows[runner].append(
            {
                **record,
                "served": trace["totals"]["served_models"],
                "review": note,
                "audio_reference_matches": trace["audio"]["file"] == audio_file,
                "ticket": bool(trace["ended"].get("ticket_id")),
                "customer_turns": sum(t["role"] == "customer" for t in trace["turns"]),
            }
        )
    require(not expected, f"missing {expected}")
    return {"configuration": group, "shop_date": manifest["shop_date"], **rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="*", type=Path)
    parser.add_argument("--endpoint", type=Path)
    args = parser.parse_args()
    if args.endpoint:
        print(json.dumps(endpoint(args.endpoint), indent=2))
        raise SystemExit
    print(json.dumps({"historical": history(), "fresh": fresh(args.folders)}, ensure_ascii=False, indent=2))
