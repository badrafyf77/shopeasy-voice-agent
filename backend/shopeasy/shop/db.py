"""SQLite access for the fake shop (WAL, foreign keys on)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


def connect(path: str | Path) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def shop_today(conn: sqlite3.Connection) -> date:
    """The shop's frozen business date, set by the seed, so demo scenarios never drift."""
    row = conn.execute("SELECT value FROM meta WHERE key = 'today'").fetchone()
    if row is None:
        raise RuntimeError("Shop database is not seeded (meta.today missing).")
    return date.fromisoformat(row["value"])


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
