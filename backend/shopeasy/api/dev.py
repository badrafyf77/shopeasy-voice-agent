"""Dev recording mode (plan 6.6, page in Phase 7.6): saves your eval clips to data/audio (gitignored).

Off by default (SHOPEASY_DEV_RECORDING); real calls have their own recording (decision 0009). Even when on,
it needs the admin token, takes only WAV files with a safe name, and caps their size.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request

from shopeasy.api.manager import require_admin
from shopeasy.config import settings
from shopeasy.evals.l3 import CLIPS, load_clips

MAX_BYTES = 10 * 1024 * 1024  # ~5 min of 16 kHz mono 16-bit audio
ClipName = Annotated[str, Path(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]


def require_dev_recording() -> None:
    if not settings.dev_recording:
        raise HTTPException(404)  # the endpoint does not exist unless the mode is on


router = APIRouter(prefix="/api/dev", dependencies=[Depends(require_dev_recording), Depends(require_admin)])


@router.get("/clips")
async def clips() -> dict:
    """The L3 clips you record (plan 8.1), with the words to say and whether the file is there yet."""
    if not CLIPS.exists():  # the Docker image has no eval datasets: record with the local backend
        return {"clips": []}
    return {
        "clips": [
            c.model_dump(include={"name", "text", "noisy"})
            | {"recorded": (settings.audio_dir / f"{c.name}.wav").exists()}
            for c in load_clips()
            if c.source == "recorded"
        ]
    }


@router.put("/recordings/{name}")
async def save_recording(name: ClipName, request: Request) -> dict:
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        raise HTTPException(413, "clip too large")
    body = await request.body()
    if len(body) > MAX_BYTES:
        raise HTTPException(413, "clip too large")
    if body[:4] != b"RIFF" or body[8:12] != b"WAVE":
        raise HTTPException(415, "a WAV file is expected")
    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    path = settings.audio_dir / f"{name}.wav"
    path.write_bytes(body)
    return {"saved": path.name, "bytes": len(body)}
