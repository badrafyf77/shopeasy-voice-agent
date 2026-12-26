"""Build the local weekly call analysis from saved scores and human reviews."""

from __future__ import annotations

import argparse
import html
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path
from statistics import correlation, mean, quantiles

from shopeasy.config import load_settings
from shopeasy.evals import monitoring, monitoring_judges, review_queue
from shopeasy.evals.rates import tpr_tnr
from shopeasy.live.recording import call_waits


def _table(headers: tuple, rows) -> str:
    def row(tag, cells):
        return "<tr>" + "".join(f"<{tag}>{html.escape(str(cell))}</{tag}>" for cell in cells) + "</tr>"

    return (
        f"<table><thead>{row('th', headers)}</thead><tbody>"
        + "".join(row("td", r) for r in rows)
        + "</tbody></table>"
    )


def _features(trace: dict, audio_dir: Path) -> dict:
    return {
        "Turns": sum(t["role"] == "customer" for t in trace["turns"]),
        "Length (seconds)": trace["duration_s"],
        "Wait for the first reply (seconds)": next(
            iter(call_waits(trace, audio_dir / f"{trace['call_id']}.wav")), None
        ),
        "Shop tool calls": sum(len(t.get("shop_calls") or []) for t in trace["brain_turns"]),
        "Tokens": trace["totals"]["tokens"] if trace["totals"]["lm_calls"] else None,
        "Reported model cost": trace["totals"]["cost_usd"] if trace["totals"]["lm_calls"] else None,
    }


def _intent(trace: dict) -> str:
    """Group by the specialist routes recorded for the call."""
    routes = {route["name"] for turn in trace["brain_turns"] for route in turn.get("route") or []
              if route["name"] in ("ask_orders", "ask_returns_refunds", "ask_faq", "ask_catalog")}  # fmt: skip
    return ", ".join(name.removeprefix("ask_") for name in sorted(routes)) or "unknown"


def _reply_patterns(traces: list[dict]) -> Counter:
    patterns: Counter = Counter()
    for trace in traces:
        sara = [t for t in trace["turns"] if t["role"] == "sara" and t["turn"] > 0]
        tool_turns = {s["turn"] for s in trace["steps"] if s["kind"] == "tool_call"}
        waits = {s["turn"] for s in trace["steps"] if s["kind"] == "waiting_line"}
        for turn in sara:
            patterns[("tool-assisted" if turn["turn"] in tool_turns else "no tool",
                      "with waiting audio" if turn["turn"] in waits else "without waiting audio",
                      "short" if len((turn["text"] or "").split()) <= 20 else "long")] += 1  # fmt: skip
    return patterns


def _distribution(values: list[tuple[str, float]]) -> tuple[list[int], list[str]]:
    if not values:
        return [], []
    numbers = [value for _, value in values]
    low, high = min(numbers), max(numbers)
    bins = [0] * 8
    for value in numbers:
        bins[min(7, int(8 * (value - low) / (high - low)) if high > low else 0)] += 1
    q1, _, q3 = quantiles(numbers, n=4, method="inclusive") if len(numbers) > 1 else [low] * 3
    iqr = q3 - q1
    outliers = [cid[:8] for cid, value in values if not q1 - 1.5 * iqr <= value <= q3 + 1.5 * iqr]
    return bins, outliers


def build(traces: list[dict], labels: dict[str, list[dict]], reviews: list[dict], now: datetime,
          audio_dir: Path) -> str:  # fmt: skip
    charts, cross, drift, correlations = [], [], [], []
    features = {t["call_id"]: _features(t, audio_dir) for t in traces}
    metrics = next(iter(features.values()), {})
    for name in metrics:
        values = [(cid, row[name]) for cid, row in features.items() if row[name] is not None]
        bins, outliers = _distribution(values)
        if not bins:
            continue
        numbers = [value for _, value in values]
        bars = "".join(
            f"<span style='height:{100 * n / max(bins):.0f}%' title='{n} calls'></span>" for n in bins
        )
        charts.append(f"<figure><figcaption>{html.escape(name)}</figcaption><div class='hist'>{bars}</div>"
                      f"<p>n={len(numbers)} · {min(numbers):.3g} to {max(numbers):.3g} · mean {mean(numbers):.3g}"
                      f"<br>IQR outliers {html.escape(', '.join(outliers) or 'none')}</p></figure>")  # fmt: skip
    for a, b in combinations(metrics, 2):
        pairs = [(v[a], v[b]) for v in features.values() if v[a] is not None and v[b] is not None]
        if len(pairs) < 3:
            continue
        x, y = zip(*pairs, strict=True)
        if len(set(x)) > 1 and len(set(y)) > 1:
            correlations.append((a, b, len(pairs), f"{correlation(x, y):.2f}"))
    buckets = defaultdict(list)
    for trace in traces:
        versions = trace["versions"] or {}
        session = trace["monitoring"].get("session_success")
        lang = (trace["ended"] or {}).get("language") or "unknown"
        length = "short" if trace["duration_s"] < 60 else "medium" if trace["duration_s"] < 180 else "long"
        for dim, value in (
            ("Language", lang), ("Length", length), ("Intent (route)", _intent(trace)),
            ("Caller type", trace["caller_type"]), ("Brain model", versions.get("brain_model")),
            ("Sara version", versions.get("sara")), ("Language × length", f"{lang} / {length}"),
        ):  # fmt: skip
            buckets[(dim, value or "unknown")].append(None if session is None else session["fail"])
    for (dim, value), outcomes in sorted(buckets.items()):
        cross.append(
            (dim, value, len(outcomes), outcomes.count(False), outcomes.count(True), outcomes.count(None))
        )
    indexed = {t["call_id"]: t for t in traces}
    for name, model in monitoring_judges.models().items():
        pairs = []
        for action in reviews:
            if action.get("split") != "test":
                continue
            cid = action["call_id"]
            latest = (labels.get(cid) or [{}])[-1]
            score = indexed.get(cid, {}).get("monitoring", {}).get(name, {})
            if latest.get("verdict") not in ("pass", "fail") or score.get("model") != model:
                continue
            human = (
                latest["verdict"] == "fail"
                if name == "session_success"
                else name in (latest.get("modes") or [])
            )
            pairs.append((human, score["fail"]))
        if len({h for h, _ in pairs}) < 2:
            drift.append((name, model, len(pairs), "—", "—"))
            continue
        tpr, tnr = tpr_tnr(pairs)
        drift.append((name, model, len(pairs), f"{tpr:.0%}" if any(not p[0] for p in pairs) else "—",
                      f"{tnr:.0%}" if any(p[0] for p in pairs) else "—"))  # fmt: skip
    guard = [(r["name"], r["passing"], r["trips"], r["pending"], r["false_positives"],
              "—" if r["rate"] is None else f"{r['rate']:.1%}", r["action"])
             for r in monitoring.guardrails(traces, labels)]  # fmt: skip
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>ShopEasy weekly analysis</title>
<style>body{{font:15px/1.5 system-ui;max-width:74rem;margin:2rem auto;padding:0 1rem;color:#172321}}
table{{border-collapse:collapse;margin-bottom:2rem}}td,th{{padding:.4rem .7rem;border-bottom:1px solid #d5e2df;text-align:left}}
.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.75rem}}
figure{{margin:0;border:1px solid #d5e2df;padding:.8rem}}figcaption{{font-weight:600}}.hist{{height:70px;display:flex;align-items:end;gap:.2rem;margin-top:.6rem}}
.hist span{{flex:1;background:#236b5e;min-height:1px}}</style>
<h1>Weekly call analysis</h1><p>{now.date().isoformat()} · {len(traces)} completed real calls in the window.</p>
<h2>Distributions and IQR outliers</h2><div class="charts">{"".join(charts)}</div>
<h2>Session verdicts by slice</h2>{_table(("Dimension", "Slice", "Calls", "Pass", "Fail", "Pending"), cross)}
<h2>Correlations</h2>{_table(("Measure", "Measure", "n", "Pearson r"), correlations)}
<h2>Sara reply patterns</h2>{_table(("Tool use", "Waiting", "Reply length", "Replies"), [(*key, n) for key, n in _reply_patterns(traces).most_common()])}
<h2>Guardrails on human-reviewed passing calls</h2>{_table(("Guardrail", "Passing calls", "Trips", "Pending", "False positives", "Rate (target <1%)", "Trip action"), guard)}
<h2>Judge drift on fresh test reviews</h2>{_table(("Evaluator", "Model", "n", "TPR", "TNR"), drift)}
<p>Compare within language and length slices before interpreting a difference. A candidate pattern needs a human review
of at least 20 calls and a testable rule that holds on 70–80% of them.</p></html>"""


def main() -> None:
    settings = load_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--out", type=Path, default=settings.log_dir.parent / "reviews")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be positive")
    now = datetime.now(review_queue.TZ)
    since = now - timedelta(days=args.days)
    traces = [
        t
        for t in monitoring.completed_calls(settings.log_dir)
        if datetime.fromisoformat(t["ended_at"]) >= since
    ]
    labels = review_queue.load_labels(settings.reviews_path)
    actions = [
        r
        for t in traces
        for r in review_queue.actions(settings.log_dir, t["call_id"])
        if r["action"] == "judge"
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"monitoring-{now.date().isoformat()}.html"
    path.write_text(build(traces, labels, actions, now, settings.call_audio_dir), encoding="utf-8")
    print(f"{path} · {len(traces)} real calls")


if __name__ == "__main__":
    main()
