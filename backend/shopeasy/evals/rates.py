"""A failure rate we can trust (plan 15.6, EVALS-DESIGN §6, ch5): the judge's observed rate, corrected for its
known errors (Rogan–Gladen), with a 95% bootstrap range. The same method as the `judgy` package, in a few lines,
so no new dependency. Decisions use the low end of the range.

TPR = the judge says Pass when you said Pass; TNR = the judge says Fail when you said Fail (measured on test).
"""

from __future__ import annotations

import random


def rogan_gladen(observed_pass: float, tpr: float, tnr: float) -> float | None:
    """The true pass rate behind an observed one; None when the judge is no better than chance."""
    if tpr + tnr - 1 <= 0:
        return None
    return min(1.0, max(0.0, (observed_pass + tnr - 1) / (tpr + tnr - 1)))


def tpr_tnr(pairs: list[tuple[bool, bool]]) -> tuple[float, float]:
    """`pairs` = (you said Fail, the judge said Fail)."""
    passes = [j for h, j in pairs if not h]
    fails = [j for h, j in pairs if h]
    tpr = sum(not j for j in passes) / len(passes) if passes else 1.0
    tnr = sum(fails) / len(fails) if fails else 1.0
    return tpr, tnr


def corrected(pairs: list[tuple[bool, bool]], verdicts: list[bool], b: int = 2000, seed: int = 0) -> dict:
    """Failure rate on `verdicts` (the judge's Fail/Pass on the eval set), corrected with the test `pairs`.
    A code check validated as perfect gets pairs = [] and its range is the bootstrap of the count alone."""
    if not verdicts:
        return {"n": 0}
    tpr, tnr = tpr_tnr(pairs) if pairs else (1.0, 1.0)
    obs = sum(verdicts) / len(verdicts)
    point = rogan_gladen(1 - obs, tpr, tnr)
    rng, draws = random.Random(seed), []
    for _ in range(b):
        v = rng.choices(verdicts, k=len(verdicts))
        p = rng.choices(pairs, k=len(pairs)) if pairs else []
        t = rogan_gladen(1 - sum(v) / len(v), *(tpr_tnr(p) if p else (1.0, 1.0)))
        if t is not None:
            draws.append(1 - t)
    draws.sort()
    lo, hi = (draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]) if draws else (None, None)
    return {"n": len(verdicts), "observed": obs, "corrected": None if point is None else 1 - point,
            "low": lo, "high": hi, "tpr": tpr, "tnr": tnr}  # fmt: skip


def fmt(r: dict) -> str:
    if not r.get("n"):
        return "—"
    if r["corrected"] is None:
        return f"{r['observed']:.0%} observed (judge no better than chance: no correction)"
    return f"{r['corrected']:.0%} [{r['low']:.0%}–{r['high']:.0%}] (observed {r['observed']:.0%}, n={r['n']})"
