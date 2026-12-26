"""Numbers for Sara's versions, so the manager page can say "Version 3". `versions.txt` in the log dir has one
fingerprint per change, the running one last. The numbers are kept in a file because old calls get deleted."""

from __future__ import annotations

from pathlib import Path

from shopeasy.evals.monitoring import completed_calls

FILE = "versions.txt"


def _history(log_dir: Path) -> list[str]:
    try:
        return (log_dir / FILE).read_text().split()
    except FileNotFoundError:
        return []


def register(log_dir: Path, running: str) -> None:
    """At backend start. The first time, the saved calls give the earlier versions."""
    history = _history(log_dir)
    if history[-1:] == [running]:
        return
    history = history or list(dict.fromkeys(t["version"] for t in completed_calls(log_dir) if t["version"]))
    if history[-1:] != [running]:
        history.append(running)
    (log_dir / FILE).write_text("\n".join(history) + "\n")


def latest(log_dir: Path) -> str:
    return (_history(log_dir) or [""])[-1]


def numbers(log_dir: Path) -> dict[str, int]:
    return {version: n for n, version in enumerate(dict.fromkeys(_history(log_dir)), 1)}


def listed(log_dir: Path) -> list[dict]:
    """The latest version first, even before its first call, then the older ones that still have calls."""
    first: dict[str, str] = {}
    count: dict[str, int] = {}
    for t in completed_calls(log_dir):
        first.setdefault(t["version"], t["started_at"])
        count[t["version"]] = count.get(t["version"], 0) + 1
    now = latest(log_dir)
    rows = [{"id": v, "number": n, "latest": v == now, "since": first.get(v), "calls": count.get(v, 0)}
            for v, n in numbers(log_dir).items() if v == now or v in count]  # fmt: skip
    return sorted(rows, key=lambda r: (r["latest"], r["number"]), reverse=True)
