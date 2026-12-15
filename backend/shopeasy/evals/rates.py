"""Observed flag proportions and approximate score intervals for independent calls.

TPR is pass retention. TNR is failure detection. Fixed replay panels use counts only.
"""

from __future__ import annotations

from math import sqrt
from statistics import NormalDist


def rogan_gladen(observed_pass: float, tpr: float, tnr: float) -> float | None:
    """The true pass rate behind an observed one; None when the judge is no better than chance."""
    if tpr + tnr - 1 <= 0:
        return None
    return min(1.0, max(0.0, (observed_pass + tnr - 1) / (tpr + tnr - 1)))


def tpr_tnr(pairs: list[tuple[bool, bool]]) -> tuple[float, float]:
    """`pairs` = (you said Fail, the judge said Fail)."""
    passes = [j for h, j in pairs if not h]
    fails = [j for h, j in pairs if h]
    if not passes or not fails:
        raise ValueError("Calibration requires both passes and failures")
    return sum(not j for j in passes) / len(passes), sum(fails) / len(fails)


def _wilson(p: float, n: int, comparisons: int = 1) -> tuple[float, float]:
    z = NormalDist().inv_cdf(1 - 0.025 / comparisons)
    scale = 1 + z * z / n
    center = p + z * z / (2 * n)
    half = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (center - half) / scale), min(1.0, (center + half) / scale)


def observed(verdicts: list[bool]) -> dict:
    if not verdicts:
        return {"n": 0}
    if any(type(v) is not bool for v in verdicts):
        raise ValueError("Each verdict must be explicitly pass or fail")
    return {
        "n": len(verdicts),
        "flags": sum(verdicts),
        "observed": sum(verdicts) / len(verdicts),
        "corrected": None,
        "low": None,
        "high": None,
    }


def corrected(pairs: list[tuple[bool, bool]], verdicts: list[bool]) -> dict:
    """[] means a direct flag count. Call only with independent calibration for a judge."""
    result = observed(verdicts)
    if not verdicts:
        return result
    obs = result["observed"]
    if not pairs:
        lo, hi = _wilson(obs, len(verdicts))
        return result | {"low": lo, "high": hi}
    failures = sum(h for h, _ in pairs)
    if failures in (0, len(pairs)):
        return result
    tpr, tnr = tpr_tnr(pairs)
    point = rogan_gladen(1 - obs, tpr, tnr)
    if point is None:
        return result
    # Simultaneous score bounds for observed flags, specificity and sensitivity.
    # The corrected failure rate increases with observed flags and specificity.
    low, high = _wilson(obs, len(verdicts), 3)
    pl, ph = _wilson(tpr, len(pairs) - failures, 3)
    fl, fh = _wilson(tnr, failures, 3)
    lo, hi = 0.0, 1.0
    if pl + fl > 1:
        lo = min(1.0, max(0.0, (low + pl - 1) / (pl + fh - 1)))
        hi = max(0.0, min(1.0, (high + ph - 1) / (ph + fl - 1)))
    return result | {"corrected": 1 - point, "low": lo, "high": hi, "tpr": tpr, "tnr": tnr}


def fmt(r: dict) -> str:
    if not r.get("n"):
        return "—"
    if r["corrected"] is None:
        return f"{r['flags']}/{r['n']} flagged ({r['observed']:.1%})"
    return f"{r['corrected']:.0%} [{r['low']:.0%}–{r['high']:.0%}] (observed {r['observed']:.0%}, n={r['n']})"
