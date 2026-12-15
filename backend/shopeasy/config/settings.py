"""Settings from the environment (which wins), then .env.local, then .env; plus `config/limits.yaml`."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LIMITS_PATH = REPO_ROOT / "config" / "limits.yaml"


def load_env_files(root: Path) -> None:
    """Real environment variables win, then .env.local, then .env (no file overrides what is already set,
    so a shell or compose `environment:` value is never silently replaced by a file)."""
    load_dotenv(root / ".env.local")
    load_dotenv(root / ".env")


load_env_files(REPO_ROOT)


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
    brain_fallback_model: str  # another provider, used when the brain model fails (H7); "" = none
    brain_reasoning_effort: str | None  # e.g. low; None = the model's default (latency, plan 8.4)
    judge_model: str
    reflection_model: str
    embedding_model: str
    mlflow_tracking_uri: str
    backend_host: str
    backend_port: int
    allowed_origins: tuple[str, ...]
    db_path: Path
    workflow_db_path: Path  # LangGraph checkpoints of the durable refund workflow (backend only)
    search_cache_dir: Path
    log_dir: Path  # per-call JSONL + security log (PII masked)
    audio_dir: Path  # dev recording mode only: your eval clips (gitignored)
    reports_dir: Path  # eval run reports, read by the manager page
    call_audio_dir: Path  # real calls' audio, one stereo WAV per call (plan 12.5, Q1), kept with the call log
    reviews_path: Path  # your review labels (plan 12.6), append-only so every edit keeps its history
    record_calls: bool  # on: real calls' audio is saved (EVALS-DESIGN §14 Q1 = yes)
    dev_recording: bool  # off by default: the eval-clip recording page (plan 6.6)
    monitor_correction: bool  # experimental, off: Sara is asked to take back a hard transcript flag
    monitoring_judges: bool  # enable after authorizing paid scoring of recorded call transcripts
    mcp_readonly_url: str
    mcp_readwrite_url: str
    mcp_allowed_hosts: tuple[str, ...]
    limits: dict[str, Any] = field(repr=False)


def load_limits(path: Path = DEFAULT_LIMITS_PATH) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text())


def _csv(value: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in value.split(",") if v.strip())


def _on(value: str) -> bool:
    return value.strip().lower() in ("1", "true", "yes", "on")


def load_settings() -> Settings:
    env = os.getenv
    backend_host = env("SHOPEASY_BACKEND_HOST", "127.0.0.1")
    backend_port = int(env("SHOPEASY_BACKEND_PORT", "8000"))
    return Settings(
        google_api_key=env("GOOGLE_API_KEY", ""),
        openai_api_key=env("OPENAI_API_KEY", ""),
        jwt_secret=env("SHOPEASY_JWT_SECRET", ""),
        admin_token=env("SHOPEASY_ADMIN_TOKEN", ""),
        live_model=env("SHOPEASY_LIVE_MODEL", "gemini-4-live"),  # picked by L2 evals (decision 0005)
        fallback_live_model=env("SHOPEASY_FALLBACK_LIVE_MODEL", "gemini-3.8-live"),
        brain_model=env("SHOPEASY_BRAIN_MODEL", "openai/gpt-6-luna"),
        brain_reasoning_effort=env("SHOPEASY_BRAIN_REASONING", "low") or None,  # decision 0007
        brain_fallback_model=env("SHOPEASY_BRAIN_FALLBACK_MODEL", "gemini/gemini-3.8-flash"),
        judge_model=env("SHOPEASY_JUDGE_MODEL", "openai/gpt-6.1-terra"),
        reflection_model=env("SHOPEASY_REFLECTION_MODEL", "openai/gpt-6.2-sol"),
        embedding_model=env("SHOPEASY_EMBEDDING_MODEL", "openai/text-embedding-3-small"),
        mlflow_tracking_uri=env("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"),
        backend_host=backend_host,
        backend_port=backend_port,
        allowed_origins=_csv(
            env(
                "SHOPEASY_ALLOWED_ORIGINS",
                "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:8080,http://localhost:8080",
            )
        ),
        db_path=Path(env("SHOPEASY_DB_PATH", str(REPO_ROOT / "data" / "shop.db"))),
        workflow_db_path=Path(env("SHOPEASY_WORKFLOW_DB", str(REPO_ROOT / "data" / "refund_workflows.db"))),
        search_cache_dir=Path(env("SHOPEASY_SEARCH_CACHE_DIR", str(REPO_ROOT / "data" / "search-cache"))),
        log_dir=Path(env("SHOPEASY_LOG_DIR", str(REPO_ROOT / "data" / "logs"))),
        audio_dir=Path(env("SHOPEASY_AUDIO_DIR", str(REPO_ROOT / "data" / "audio"))),
        reports_dir=Path(env("SHOPEASY_REPORTS_DIR", str(REPO_ROOT / "evals" / "reports"))),
        call_audio_dir=Path(env("SHOPEASY_CALL_AUDIO_DIR", str(REPO_ROOT / "data" / "call-audio"))),
        reviews_path=Path(env("SHOPEASY_REVIEWS_PATH", str(REPO_ROOT / "data" / "reviews.jsonl"))),
        record_calls=_on(env("SHOPEASY_RECORD_CALLS", "true")),
        dev_recording=_on(env("SHOPEASY_DEV_RECORDING", "false")),
        monitor_correction=_on(env("SHOPEASY_MONITOR_CORRECTION", "false")),
        monitoring_judges=_on(env("SHOPEASY_MONITORING_JUDGES", "false")),
        mcp_readonly_url=env("SHOPEASY_MCP_READONLY_URL", "http://127.0.0.1:8001/mcp"),
        mcp_readwrite_url=env("SHOPEASY_MCP_READWRITE_URL", "http://127.0.0.1:8002/mcp"),
        mcp_allowed_hosts=_csv(env("SHOPEASY_MCP_ALLOWED_HOSTS", "127.0.0.1:*,localhost:*")),
        limits=load_limits(Path(env("SHOPEASY_LIMITS_PATH", str(DEFAULT_LIMITS_PATH)))),
    )


settings = load_settings()
