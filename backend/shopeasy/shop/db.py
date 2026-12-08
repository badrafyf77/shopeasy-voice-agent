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


# Day dates written in shop time. Returns and refunds made during calls (proposal_id set) carry the real
# day they happened, so they never move.
_SHIFTED = {
    "orders": ("ordered_on", "delivered_on"),
    "deliveries": ("eta",),
    "tracking_events": ("happened_on",),
    "returns": ("created_on",),
    "refunds": ("created_on", "decided_on"),
}


def shift_dates(conn: sqlite3.Connection, to: date) -> int:
    """Move the shop's world so `today` is `to`, keeping every "N days ago" (decision 0008).
    Returns the number of days moved."""
    conn.execute("BEGIN IMMEDIATE")  # two servers start together: only one moves the dates
    try:
        days = (to - shop_today(conn)).days
        if days:
            for table, cols in _SHIFTED.items():
                sets = ", ".join(f"{c} = date({c}, '{days:+d} days')" for c in cols)
                where = " WHERE proposal_id IS NULL" if table in ("returns", "refunds") else ""
                conn.execute(f"UPDATE {table} SET {sets}{where}")
            conn.execute("UPDATE meta SET value = ? WHERE key = 'today'", (to.isoformat(),))
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return days


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
