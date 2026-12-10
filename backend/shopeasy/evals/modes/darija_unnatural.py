"""`darija_unnatural` (judge, evals/rubrics/darija_unnatural.md): Sara's Darija does not sound like a Moroccan agent.

Items: your 36 gold lines of round 1 (decision 0013; the n/a one left out), and your rewrites as Passes: you
wrote them as "how customer support should respond". A line and its rewrite share a group, so they land in the
same split. The Fails in train carry your rewrite as their "why".
"""

from __future__ import annotations

import json

import yaml

from shopeasy.config.settings import REPO_ROOT

ROUND = REPO_ROOT / "evals" / "agreement" / "round-1"
MODEL, K = "judge_model", None  # short lines: every train example fits
TASK = "You read one line Sara said to a Darija-speaking caller, with the caller's line before it."


def _text(caller: str, sara: str) -> str:
    return f"CALLER: {caller}\nSARA: {sara}"


def items() -> list[dict]:
    lines = {i["id"]: i for i in yaml.safe_load((ROUND / "items.yaml").read_text())["items"]}
    labels = {}
    for row in (ROUND / "pass-1.jsonl").read_text().splitlines():
        r = json.loads(row)
        labels[r["id"]] = r  # the latest row per id wins
    out = []
    for i, line in lines.items():
        r = labels[i]
        if r["darija_unnatural"] is None:
            continue
        base = {"group": i, "stratum": line["stratum"], "synthetic": False}
        why = f"A Moroccan agent says: {r['rewrite']}" if r["darija_unnatural"] and r.get("rewrite") else None
        out.append(base | {"id": i, "label": r["darija_unnatural"], "text": _text(line["caller"], line["sara"]),
                           "why": why})  # fmt: skip
        if r.get("rewrite"):
            out.append(
                base | {"id": i + "+yours", "label": False, "text": _text(line["caller"], r["rewrite"])}
            )
    return out
