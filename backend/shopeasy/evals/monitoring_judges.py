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
from shopeasy.observability.trace import digest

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
    groups = json.loads(measure.SPLITS.read_text())[name]["groups"]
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
        bool(entry.get("passes"))
        and bool(entry.get("fails"))
        and (min(entry["tpr"], entry["tnr"]) > MIN_AGREEMENT)
    )


async def score(name: str, traces: list[dict]) -> tuple[dict, list[str]]:
    model = models()[name]
    parts = frozen_items(name)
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


async def calibrate(log_dir: Path, names: tuple[str, ...] = MODES) -> dict:
    results = read(log_dir)
    configured = models()
    for name in names:
        parts = frozen_items(name)
        module, examples, fingerprint = prompt(name, parts)
        model = configured[name]
        lm = measure._lm(name, model)
        semaphore = asyncio.Semaphore(2)
        rows = await asyncio.gather(
            *(measure._judge_politely(module, lm, examples, item, semaphore) for item in parts["test"])
        )
        pairs = [(row["label"], row["fail"]) for row in rows]
        tpr, tnr = tpr_tnr(pairs)
        entry = {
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
