"""Phase 17 Modal judges and their held-out calibration, separate from the deploy gate."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from shopeasy.evals import measure
from shopeasy.evals.modes import judge
from shopeasy.evals.rates import tpr_tnr
from shopeasy.observability.trace import digest, load_trace

MODES = ("session_success", "answers_alone", "contradicts_itself")
FILE = "monitoring-calibration.json"
MIN_AGREEMENT = 0.90


def models() -> dict[str, str]:
    deepseek = os.getenv("MODAL_BRAIN_MODEL", "modal/deepseek-ai/DeepSeek-V4.1-Flash-1017")
    kimi = os.getenv("SHOPEASY_MONITORING_KIMI_MODEL", "modal/moonshotai/Kimi-K3.1-Pro")
    choices = dict.fromkeys(MODES, deepseek)
    choices["answers_alone"] = kimi
    choices["contradicts_itself"] = kimi
    for name, default in choices.items():
        chosen = os.getenv(f"SHOPEASY_MONITORING_{name.upper()}_MODEL", default)
        if chosen not in (deepseek, kimi) or not chosen.startswith("modal/"):
            raise ValueError(f"Monitoring {name} requires the configured Modal DeepSeek or Kimi model")
        choices[name] = chosen
    return choices


def prompt(name: str, parts: dict) -> tuple:
    criterion = measure.mode(name)
    module = judge.make(name, criterion.TASK)
    examples = judge.shots(parts.get("train", []), criterion.K)
    return module, examples, digest(module.signature.instructions, examples)


def frozen_items(name: str) -> dict[str, list[dict]]:
    """Use the original split even after the manager labels new live calls."""
    frozen = json.loads(measure.SPLITS.read_text())[name]
    if "content" in frozen:
        return measure.split_items(name)
    groups = frozen["groups"]
    parts: dict[str, list[dict]] = {}
    for item in measure.mode(name).items():
        if split := groups.get(item["group"]):
            parts.setdefault(split, []).append(item)
    return parts


def read(log_dir: Path) -> dict:
    try:
        return json.loads((log_dir / FILE).read_text())
    except FileNotFoundError:
        return {}


def qualified(entry: dict) -> bool:
    return (
        entry.get("independent") is True
        and entry.get("passes", 0) >= 30
        and entry.get("fails", 0) >= 30
        and (min(entry["tpr"], entry["tnr"]) > MIN_AGREEMENT)
    )


async def score(name: str, traces: list[dict]) -> tuple[dict, list[str]]:
    model = models()[name]
    # A zero-shot online judge uses the rubric and the supplied traces. Review files
    # and frozen development inputs belong to the offline comparison and calibration paths.
    parts = frozen_items(name) if measure.mode(name).K else {}
    module, examples, fingerprint = prompt(name, parts)
    lm = measure._lm(name, model)
    semaphore = asyncio.Semaphore(2)
    rows = await asyncio.gather(
        *(measure._judge_politely(module, lm, examples, item, semaphore)
          for item in measure.judge_items(name, traces))
    )  # fmt: skip
    scores = {row["id"]: {"fail": row["fail"], "model": model, "prompt": fingerprint} for row in rows}
    notes = [f"- {row['id']} {name}: {row['why']}" for row in rows if row["fail"]]
    return scores, notes


def holdout(log_dir: Path, name: str, parts: dict) -> list[dict]:
    """A separately adjudicated sample of previously unseen ordinary calls, one per family."""
    path = log_dir / "holdout" / f"{name}.jsonl"
    if not path.is_file():
        raise ValueError(f"Missing independent calibration file {path}. See docs/evals/measure.md.")
    archive = {g for data in json.loads(measure.ARCHIVE.read_text()).values() for g in data["groups"]}
    archive.update(g for data in json.loads(measure.SPLITS.read_text()).values() for g in data["groups"])
    seen, families, items, versions = set(), set(), [], set()
    prior = {i["text"] for rows in parts.values() for i in rows}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        cid, family = row["call_id"], row["family"]
        if (
            not cid
            or Path(cid).name != cid
            or cid in seen
            or cid[:8] in archive
            or not family.strip()
            or family in families
            or row.get("adjudicated") is not True
            or type(row.get("fail")) is not bool
        ):
            raise ValueError(f"Invalid or overlapping holdout example {cid}")
        trace = load_trace(log_dir / "calls" / f"{cid}.jsonl")
        if (
            trace["call_id"] != cid
            or trace["runner"] != "real"
            or not trace["ended_at"]
            or not (trace["versions"] or {}).get("backend")
        ):
            raise ValueError(f"Expected a complete versioned real call {cid}")
        if any(
            s["kind"] == "capture_status" and s["data"].get("status") != "complete" for s in trace["steps"]
        ):
            raise ValueError(f"Incomplete capture {cid}")
        versions.add(json.dumps(trace["versions"], sort_keys=True))
        (item,) = measure.judge_items(name, [trace])
        if item["text"] in prior or not item["text"].strip():
            raise ValueError(f"Duplicate or empty judge input {cid}")
        prior.add(item["text"])
        seen.add(cid)
        families.add(family)
        items.append(item | {"label": row["fail"], "group": family})
    if len(versions) != 1 or min(sum(i["label"] == label for i in items) for label in (True, False)) < 30:
        raise ValueError(f"{name} needs one configuration and at least 30 passes and 30 failures")
    return items


async def calibrate(log_dir: Path, names: tuple[str, ...] = MODES) -> dict:
    results = read(log_dir)
    configured = models()
    samples = {name: holdout(log_dir, name, frozen_items(name)) for name in names}
    for name in names:
        parts = frozen_items(name)
        module, examples, fingerprint = prompt(name, parts)
        model = configured[name]
        lm = measure._lm(name, model)
        semaphore = asyncio.Semaphore(2)
        rows = await asyncio.gather(
            *(measure._judge_politely(module, lm, examples, item, semaphore) for item in samples[name])
        )
        pairs = [(row["label"], row["fail"]) for row in rows]
        tpr, tnr = tpr_tnr(pairs)
        entry = {
            "independent": True, "content": measure.content_hash(samples[name]),
            "call_ids": [i["id"] for i in samples[name]],
            "model": model, "prompt": fingerprint, "at": datetime.now(UTC).isoformat(),
            "tpr": tpr, "tnr": tnr, "passes": sum(not human for human, _ in pairs),
            "fails": sum(human for human, _ in pairs), "pairs": pairs,
        }  # fmt: skip
        results.setdefault(name, {})[model] = entry
        with NamedTemporaryFile("w", dir=log_dir, delete=False) as file:
            json.dump(results, file, indent=2)
        Path(file.name).replace(log_dir / FILE)
        print(f"{name} · {model} · TPR {tpr:.0%}, TNR {tnr:.0%}, n={len(rows)}", flush=True)
    return results
