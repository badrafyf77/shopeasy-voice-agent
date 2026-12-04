"""Settings from the environment (.env, then .env.local) plus `config/limits.yaml`."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LIMITS_PATH = REPO_ROOT / "config" / "limits.yaml"

load_dotenv(REPO_ROOT / ".env")
load_dotenv(REPO_ROOT / ".env.local", override=True)


@dataclass(frozen=True)
class Settings:
    # secrets: repr=False keeps them out of logs and tracebacks
    google_api_key: str = field(repr=False)
    openai_api_key: str = field(repr=False)
    jwt_secret: str = field(repr=False)
    admin_token: str = field(repr=False)
    live_model: str
    fallback_live_model: str
    brain_model: str
    judge_model: str
    reflection_model: str
    embedding_model: str
    mlflow_tracking_uri: str
    backend_host: str
    backend_port: int
    frontend_host: str
    frontend_port: int
    live_ws_url: str
    allowed_origins: tuple[str, ...]
    limits: dict[str, Any] = field(repr=False)


def load_limits(path: Path = DEFAULT_LIMITS_PATH) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text())


def load_settings() -> Settings:
    env = os.getenv
    backend_host = env("SHOPEASY_BACKEND_HOST", "127.0.0.1")
    backend_port = int(env("SHOPEASY_BACKEND_PORT", "8000"))
    return Settings(
        google_api_key=env("GOOGLE_API_KEY", ""),
        openai_api_key=env("OPENAI_API_KEY", ""),
        jwt_secret=env("SHOPEASY_JWT_SECRET", ""),
        admin_token=env("SHOPEASY_ADMIN_TOKEN", ""),
        live_model=env("SHOPEASY_LIVE_MODEL", "gemini-3.1-flash-live-preview"),
        fallback_live_model=env(
            "SHOPEASY_FALLBACK_LIVE_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025"
        ),
        brain_model=env("SHOPEASY_BRAIN_MODEL", "openai/gpt-6-luna"),
        judge_model=env("SHOPEASY_JUDGE_MODEL", "openai/gpt-6.1-terra"),
        reflection_model=env("SHOPEASY_REFLECTION_MODEL", "openai/gpt-6.2-sol"),
        embedding_model=env("SHOPEASY_EMBEDDING_MODEL", "openai/text-embedding-3-small"),
        mlflow_tracking_uri=env("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"),
        backend_host=backend_host,
        backend_port=backend_port,
        frontend_host=env("SHOPEASY_FRONTEND_HOST", "127.0.0.1"),
        frontend_port=int(env("SHOPEASY_FRONTEND_PORT", "8080")),
        live_ws_url=env("SHOPEASY_LIVE_WS_URL", f"ws://127.0.0.1:{backend_port}/live"),
        allowed_origins=tuple(
            o.strip()
            for o in env("SHOPEASY_ALLOWED_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080").split(",")
            if o.strip()
        ),
        limits=load_limits(Path(env("SHOPEASY_LIMITS_PATH", str(DEFAULT_LIMITS_PATH)))),
    )


settings = load_settings()
