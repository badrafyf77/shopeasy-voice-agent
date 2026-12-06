"""L3 audio evals (plan 8.1–8.3, book D12): the L2 scenarios spoken, one clip per customer turn.

`evals/datasets/l3_clips.yaml` names the scenarios; this turns it into the clip list (name, words, source).
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.live_scenarios import load_live

CLIPS = REPO_ROOT / "evals" / "datasets" / "l3_clips.yaml"
SCENARIOS = REPO_ROOT / "evals" / "datasets" / "live_scenarios.yaml"


class Clip(BaseModel):
    name: str  # <scenario>-t<turn>; the file is <audio_dir>/<name>.wav
    scenario: str
    turn: int
    language: str
    text: str  # what the customer says
    noisy: bool
    barge_in: bool  # spoken over Sara's answer (plan 8.5)
    source: Literal["recorded", "tts"]


def load_clips(path: Path = CLIPS, scenarios: Path = SCENARIOS) -> list[Clip]:
    spec = yaml.safe_load(path.read_text())
    by_id = {s.id: s for s in load_live(scenarios)}
    clips = [
        Clip(
            name=f"{sid}-t{i}",
            scenario=sid,
            turn=i,
            language=by_id[sid].language,
            text=turn.customer,
            noisy=f"{sid}-t{i}" in spec.get("noisy", []),
            barge_in=f"{sid}-t{i}" in spec.get("barge_in", []),
            source=source,
        )
        for source in ("recorded", "tts")
        for sid in spec.get(source, [])
        for i, turn in enumerate(by_id[sid].turns)
    ]
    if unknown := set(spec.get("noisy", []) + spec.get("barge_in", [])) - {c.name for c in clips}:
        raise ValueError(f"noisy or barge-in clips not in the list: {sorted(unknown)}")
    return clips
