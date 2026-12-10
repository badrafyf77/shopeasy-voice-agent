"""Darija agreement, you against yourself (plan 14.4, decision 0013, evals book ch4), and the anchor set (14.6).

    uv run python -m shopeasy.evals.agreement pick --round 1            # Claude: choose the items (free)
    uv run python -m shopeasy.evals.agreement label --round 1 --pass 1  # you, ~20–30 min, no LLM help
    uv run python -m shopeasy.evals.agreement label --round 1 --pass 2  # you again, at least 7 days later
    uv run python -m shopeasy.evals.agreement report --round 1          # κ per criterion + the sheet of changes
    uv run python -m shopeasy.evals.agreement anchor                    # your first vs latest label, anchor calls

Each item is one Sara line with the caller's line before it, judged on the two Darija criteria
(`evals/rubrics/wrong_language.md`, `darija_unnatural.md`). The second pass never shows the first one, and its
order is shuffled differently. Claude picks the items and moderates; it never labels.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from shopeasy.config import settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.observability.trace import load_trace

AGREEMENT, RUBRICS = REPO_ROOT / "evals" / "agreement", REPO_ROOT / "evals" / "rubrics"
ANCHORS = REPO_ROOT / "evals" / "anchor_set.yaml"
CRITERIA = ("wrong_language", "darija_unnatural")
WEEK = timedelta(days=7)
# The traces the items come from: your real calls and the round-3 replays (taxonomy). Both are gitignored, so
# `pick` runs on this machine; the chosen items are copied into items.yaml, which is committed.
SOURCES = (REPO_ROOT / "data" / "logs" / "calls",
           REPO_ROOT / "evals" / "reports" / "sim-20261209-210247-gemini-4-live" / "traces" / "calls")  # fmt: skip
# Borderline on purpose (ch4): lines that mix scripts or languages, and waiting lines, are over-sampled. "v1":
# Darija replies of the v1 Live evals (2026-12-05), which still mixed French and English, minus the ones you
# already relabelled (you would remember them).
STRATA = {"mixed": 12, "waiting": 6, "other": 12, "v1": 6}
V1_REPLIES = REPO_ROOT / "evals" / "datasets" / "live_judge_labels.jsonl"
RELABELS = REPO_ROOT / "evals" / "datasets" / "relabels.jsonl"
WAITING = re.compile(r"كنقلب|خليك معايا|كنشوف|مازال كن|ثواني")


def kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's κ for two binary label lists of equal length (ch4). 1.0 when both are constant and equal."""
    n = len(a)
    p_o = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    p_e = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if p_e == 1 else (p_o - p_e) / (1 - p_e)


def band(k: float) -> str:
    """Landis & Koch, as the book quotes them."""
    for top, name in ((0, "poor"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")):
        if k <= top:
            return name
    return "almost perfect"


def _stratum(text: str) -> str:
    if (
        re.search(r"[A-Za-zÀ-ÿɛšħ]{2,}", text)
        and re.search(r"[؀-ۿ]", text)
        or re.search(r"[ɛšħ]|[a-z]\d|\d[a-z]", text)
    ):
        return "mixed"
    return "waiting" if WAITING.search(text) and len(text) < 80 else "other"


def candidates(sources: tuple[Path, ...] = SOURCES) -> list[dict]:
    """Every distinct Sara line of the source calls whose call or caller line is Darija, with the caller's line."""
    out, seen = [], set()
    for folder in sources:
        for path in sorted(folder.glob("*.jsonl")):
            t = load_trace(path)
            caller = ""
            for line in t["turns"]:
                text = (line["text"] or "").strip()
                if line["role"] == "customer":
                    caller = text
                elif text and text not in seen and (re.search(r"[؀-ۿ]", text + caller)):
                    seen.add(text)
                    out.append(
                        {"source": f"{t['call_id'][:8]}#{line['turn']}", "caller": caller, "sara": text}
                    )
    return out


def v1_candidates() -> list[dict]:
    seen = {r["item"] for r in _rows(RELABELS)}
    return [{"source": r["item"].split("/", 1)[-1], "caller": r["customer_words"].splitlines()[-1], "sara": r["reply"]}
            for r in _rows(V1_REPLIES) if r["language"] == "darija" and r["item"] not in seen]  # fmt: skip


def pick(seed: int, sources: tuple[Path, ...] = SOURCES, strata: dict[str, int] = STRATA) -> list[dict]:
    rng, pool, items = random.Random(seed), candidates(sources), []
    for name, n in strata.items():
        group = v1_candidates() if name == "v1" else [c for c in pool if _stratum(c["sara"]) == name]
        items += [c | {"stratum": name} for c in rng.sample(group, min(n, len(group)))]
    rng.shuffle(items)
    return [{"id": f"i{i:02d}", **c} for i, c in enumerate(items, 1)]


def _rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def _answer(ask: Callable[[str], str], prompt: str) -> bool | None | str:
    """y = Fail, n = Pass, - = does not apply, q = stop."""
    while (a := ask(prompt).strip().lower()) not in ("y", "n", "-", "q"):
        pass
    return {"y": True, "n": False, "-": None, "q": "q"}[a]


def items_of(round_: int) -> list[dict]:
    return yaml.safe_load((AGREEMENT / f"round-{round_}" / "items.yaml").read_text())["items"]


def drafts(round_: int) -> dict[str, dict]:
    """Claude's draft labels and rewrites, shown in pass 1 only, for you to correct (your call, 2026-12-10)."""
    return {r["id"]: r for r in _rows(AGREEMENT / f"round-{round_}" / "claude.jsonl")}


def labels_of(round_: int, pass_: int) -> dict[str, dict]:
    """Your labels of one pass, the latest per item (the file is append-only: a correction is a new line)."""
    return {r["id"]: r for r in _rows(AGREEMENT / f"round-{round_}" / f"pass-{pass_}.jsonl")}


def check_open(round_: int, pass_: int, now: datetime) -> None:
    """Pass 2 opens only when pass 1 is complete and a week has passed since its last label (decision 0013)."""
    if pass_ == 1:
        return
    before, n = labels_of(round_, pass_ - 1), len(items_of(round_))
    if len(before) < n:
        raise ValueError(f"pass {pass_ - 1} is not finished ({len(before)}/{n})")
    ready = max(datetime.fromisoformat(r["at"]) for r in before.values()) + WEEK
    if now < ready:
        raise ValueError(f"pass {pass_} opens on {ready:%Y-%m-%d %H:%M} UTC: a week after pass {pass_ - 1}")


def save(round_: int, pass_: int, entry: dict, now: datetime) -> dict:
    check_open(round_, pass_, now)
    if entry["id"] not in {it["id"] for it in items_of(round_)}:
        raise ValueError(f"no item {entry['id']} in round {round_}")
    entry = {**entry, "at": now.isoformat()}
    with open(AGREEMENT / f"round-{round_}" / f"pass-{pass_}.jsonl", "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def label(round_: int, pass_: int, ask: Callable[[str], str] = input, say: Callable[[str], None] = print,
          now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> int:  # fmt: skip
    """The terminal way to label (the /manager page is the other one). Shows no draft."""
    items = items_of(round_)
    out = AGREEMENT / f"round-{round_}" / f"pass-{pass_}.jsonl"
    try:
        check_open(round_, pass_, now())
    except ValueError as e:
        raise SystemExit(str(e)) from e
    done = {r["id"] for r in _rows(out)}
    todo = [it for it in items if it["id"] not in done]
    random.Random(pass_).shuffle(todo)
    say(f"Round {round_}, pass {pass_}: {len(todo)} to label ({len(done)} done). Rubrics: evals/rubrics/.\n"
        "For each criterion: y = Fail, n = Pass, - = does not apply, q = stop and continue later. No LLM help.")  # fmt: skip
    for i, it in enumerate(todo, 1):
        say(f"\n── {i}/{len(todo)}\ncaller: {it['caller'] or '(nothing yet)'}\nSara:   {it['sara']}")
        answers = {}
        for c in CRITERIA:
            answers[c] = _answer(ask, f"{c}: Fail? ")
            if answers[c] == "q":
                break
        if "q" in answers.values():
            break
        save(
            round_,
            pass_,
            {"id": it["id"], **answers, "reason": ask("why (one line, optional): ").strip()},
            now(),
        )
    return len(_rows(out))


def report(round_: int) -> str:
    folder = AGREEMENT / f"round-{round_}"
    items = {it["id"]: it for it in yaml.safe_load((folder / "items.yaml").read_text())["items"]}
    p1, p2 = labels_of(round_, 1), labels_of(round_, 2)
    lines = [f"# Agreement, round {round_}: you, pass 1 vs pass 2 (decision 0013)", "",
             f"{len(p1)} items in pass 1, {len(p2)} in pass 2. Target: κ ≥ 0.6, ≥ 0.7 before GEPA (ch4). "
             "κ is a ceiling for any judge of these criteria.", "",
             "| criterion | n | agree | κ | band | Fails pass 1 | Fails pass 2 |", "|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in CRITERIA:
        pairs = [(p1[i][c], p2[i][c]) for i in p1.keys() & p2.keys() if None not in (p1[i][c], p2[i][c])]
        if not pairs:
            lines.append(f"| {c} | 0 | – | – | – | – | – |")
            continue
        a, b = [x for x, _ in pairs], [y for _, y in pairs]
        k = kappa(a, b)
        lines.append(f"| {c} | {len(pairs)} | {sum(x == y for x, y in pairs) / len(pairs):.0%} | {k:.2f} | "
                     f"{band(k)} | {sum(a)} | {sum(b)} |")  # fmt: skip
    draft = drafts(round_)
    if draft:
        lines += ["", "**Claude's draft vs you.** Pass 1 corrected the draft, pass 2 never saw it. If pass 1 agrees with "
                  "the draft much more than pass 2 does, the draft anchored you, and pass 2 is the label to trust.", "",
                  "| criterion | draft vs pass 1 | draft vs pass 2 |", "|---|---|---|"]  # fmt: skip
        for c in CRITERIA:
            cells = []
            for mine in (p1, p2):
                pairs = [(draft[i][c], mine[i][c]) for i in draft.keys() & mine.keys()
                         if None not in (draft[i][c], mine[i][c])]  # fmt: skip
                cells.append(f"{sum(x == y for x, y in pairs)}/{len(pairs)}, κ {kappa([x for x, _ in pairs], [y for _, y in pairs]):.2f}"
                             if pairs else "–")  # fmt: skip
            lines.append(f"| {c} | {cells[0]} | {cells[1]} |")
    changed = [i for i in sorted(p1.keys() & p2.keys()) if any(p1[i][c] != p2[i][c] for c in CRITERIA)]
    word = {True: "Fail", False: "Pass", None: "n/a"}
    lines += ["", f"## The sheet: {len(changed)} items whose label changed", "",
              "For each: which word of the rubric let you read it both ways, and what rule or example would make "
              "you give the same label next time? Change the rubric (with a changelog line), not the labels. "
              "About 5 minutes each.", ""]  # fmt: skip
    for i in changed:
        it = items[i]
        lines += [f"### {i} ({it['source']}, {it['stratum']})", "", f"- caller: {it['caller'] or '–'}",
                  f"- Sara: {it['sara']}"]  # fmt: skip
        for c in CRITERIA:
            if p1[i][c] != p2[i][c]:
                lines.append(f"- **{c}**: pass 1 {word[p1[i][c]]}, pass 2 {word[p2[i][c]]}")
        lines += [f"- why, pass 1: {p1[i].get('reason') or '–'}", f"- why, pass 2: {p2[i].get('reason') or '–'}",
                  "- rubric change: ", ""]  # fmt: skip
    return "\n".join(lines) + "\n"


def anchor(reviews: Path | None = None) -> str:
    """Your label from the first sitting vs your latest one (at least a week later) on each anchor call (plan 14.6, ch4: drift)."""
    calls = yaml.safe_load(ANCHORS.read_text())["calls"]
    labels: dict[str, list[dict]] = {}
    for r in _rows(reviews or settings.reviews_path):
        labels.setdefault(r["call_id"], []).append(r)
    lines, changed = ["# Anchor set: your first label vs your latest", ""], 0
    for c in calls:
        mine = labels.get(c["call_id"], [])
        start = datetime.fromisoformat(mine[0]["at"]) if mine else None
        # Your first sitting ends with its last edit (you may change your mind within seconds, as on 91d98539).
        first = next((r for r in reversed(mine) if datetime.fromisoformat(r["at"]) - start < WEEK), None)
        later = [r for r in mine if start and datetime.fromisoformat(r["at"]) - start >= WEEK]
        if not later:
            lines.append(f"- {c['call_id'][:8]} ({c['why']}): not relabelled yet")
            continue
        a, b = (
            (first["verdict"], sorted(first.get("modes", []))),
            (later[-1]["verdict"], sorted(later[-1].get("modes", []))),
        )
        changed += a != b
        lines.append(
            f"- {c['call_id'][:8]}: {a[0]} {a[1]} → {b[0]} {b[1]}" + ("  **changed**" if a != b else "")
        )
    lines += [
        "",
        f"{changed} changed. A change is drift, or a rubric that moved: write which in the rubric's changelog.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("pick", "label", "report", "anchor"))
    p.add_argument("--round", type=int, default=1)
    p.add_argument("--pass", dest="pass_", type=int, choices=(1, 2), default=1)
    args = p.parse_args()
    folder = AGREEMENT / f"round-{args.round}"
    if args.command == "pick":
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / "items.yaml").exists():
            raise SystemExit(f"{folder / 'items.yaml'} exists: the items of a round never change")
        items = pick(seed=args.round)
        head = (f"# Round {args.round} of plan 14.4: {len(items)} Sara lines, picked by "
                "`agreement pick` (fixed seed, borderline strata over-sampled). Never edit after pass 1 starts.\n")  # fmt: skip
        (folder / "items.yaml").write_text(
            head + yaml.safe_dump({"items": items}, allow_unicode=True, sort_keys=False, width=1000)
        )
        print(f"{len(items)} items in {folder / 'items.yaml'}")
    elif args.command == "label":
        label(args.round, args.pass_)
    elif args.command == "report":
        (folder / "report.md").write_text(text := report(args.round))
        print(text)
    else:
        print(anchor())


if __name__ == "__main__":
    main()
