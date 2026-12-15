"""Inspect the audio input path with training clips and the fixture brain. No scoring."""

import asyncio
import json
import sys
from pathlib import Path

from shopeasy.config import load_settings
from shopeasy.evals.live_harness import run_live_scenario
from shopeasy.evals.live_scenarios import load_live


async def capture(out):
    root = Path("evals/datasets")
    train = json.loads((root / "live_scenarios_splits.json").read_text())["train"]
    out.mkdir(parents=True, exist_ok=False)
    for scenario in load_live(root / "live_scenarios.yaml"):
        if scenario.id not in {"faq-darija-02", "id-darija-02"} or scenario.id not in train:
            continue
        result = await run_live_scenario(
            scenario, load_settings().live_model, audio_dir=Path("data/audio"), log_dir=out, turn_timeout_s=35
        )
        print(scenario.id, "error" if result["error"] else [turn["complete"] for turn in result["turns"]])


if __name__ == "__main__":
    asyncio.run(capture(Path(sys.argv[1])))
