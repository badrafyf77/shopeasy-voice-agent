# Ch 10 — Interfaces for Human Review (notes)

Source: `docs/evals-book/chapters/ch10.md`. Figures: 10-1 EvalGen v2; 10-2 basic custom UI; 10-3 cluster view; 10-4 bulk tagging; 10-5 advanced single-trace UI; 10-6/10-7 DocWrangler review + prompt improvement. ShopEasy relevance: we already have a manager page + "your labels" review (Phase 10 runbook); this chapter says what it should grow into.

Why: humans keep reviewing a sample to catch what evaluators miss and to recalibrate them (criteria drift). Spreadsheets make every trace 3 acts of mental reconstruction (JSON blobs, truncated text); a custom view: query on top, collapsible tool-call panels, output rendered as the real thing (email looks like an email), sidebar context → **5 min → 30 s per trace**, and people *want* to look at more data.
- Build with Streamlit/Gradio/an LLM coding assistant ("HTML dashboard served via FastAPI with Pass/Fail buttons + feedback box"), or platforms (Langfuse, Braintrust, Arize Phoenix, Helicone, W&B Weave).
- If you have an observability platform, **use it for a week and write down every friction point** → that's what to build first.

## Nielsen heuristics applied (Table 10-1)
Visibility of status (which trace, how many left) · match real world (rubric terms) · user control (Next/Prev, undo, defer) · consistency · **error prevention (require rationale for Fail)** · recognition over recall (show predefined failure modes) · shortcuts for experts · minimalist (signal over noise).

## Elements and features
- Essential: full trace with **collapsed-by-default** secondary sections; **binary checkboxes for known failure modes** (axial codes); quick overall rating; **open-ended notes field** (open codes).
- Faster: **keyboard shortcuts** (N next, F fail, T tone…; **single highest-leverage feature, 2–3× throughput; add before anything else**); visual hierarchy (highlight prices/locations → facts jump out; for us: order numbers, amounts, dates); **progressive disclosure** (Pass/Fail/Defer first, failure tags only after Fail).
- Better feedback: **inline span-level annotation** (highlight the bad sentence / mark the faulty turn); feedback templates; **prominent Defer** for uncertain cases (keeps labels clean).
- Navigation: **contextual metadata** (user segment, **agent version**, automated eval results → spot version regressions); filters on product dimensions (channel; for us: language, scenario, intent); batch review + bulk actions on clusters (careful); progress counts per dimension.

## EvalGen (Shankar et al. 2024d; in ChainForge)
One output at a time, thumbs, comments, **edit past labels**, rubric builder extracting candidate criteria from the prompt. **Prioritizes traces where multiple judges disagree** (uncertainty sampling). Users showed **criteria drift** (refined definitions, revised labels, added categories). ⚠ **If reviewers can't revise earlier labels, drift silently corrupts the dataset.**

## Selecting traces for review
- **Random**: unbiased overall picture; misses rare failures; the **only unbiased estimate of overall quality** — never skip it.
- **Uncertainty sampling** (active-learning-like): judge/judge or judge/code disagreement; fails some criteria but passes others; **judge label flips across repeated temp>0 runs**.
- **Failure-driven**: anything a signal flagged (guardrail trip, thumbs-down) → high precision, low recall (never finds failures no signal looks for).
- **Blend: start 50% failure-driven / 30% uncertainty / 20% random.** Failures rare (<5%) → more random + uncertainty; common (>20%) → more failure-driven.

## Patterns across groups
- **Clustering** by metadata (persona, feature) or semantic embeddings (k-means) → systematic issues invisible one-by-one (4/5 investor emails open with pleasantries; "affordable condos near good schools" cluster ignores HOA fees, quotes school distance instead of ratings).
- **Search**: keyword, metadata filters (`agent_version`, `user_segment`, failure tags), semantic "find more like this one".

## Integrate into engineering workflow
- If nobody uses it, friction is still too high.
- **Daily/weekly job selects a batch** (sampling mix) and **notifies reviewers** (Slack/email); **immediate alerts** for safety violations, broken tool calls, major regressions → on-call.
- Feedback flows: (1) **reviewed (esp. failed) traces → CI golden set**; (2) human labels → **judge calibration** (humans keep failing what the judge passed → fix/swap judge).
- Interface actions: **"add to golden set" button**, **"file bug" prefilled with trace**, dashboard of most frequent failure types and **where reviewers disagree with judges**.

## Walkthrough: spreadsheet → simple UI → advanced UI
Advanced = rich trace layout incl. tool calls/RAG, entity highlighting, **predefined failure tags + free notes + hotkeys (N, D, T)**, trace ID + **pipeline version** shown, cluster view + bulk tagging, semantic search ("emails that sound too apologetic").
For agents also show **operational signals**: number and order of tool calls, retrieval count and whether used, rank of retrieved docs used, **tokens and cost per trace, latency per step** (catches "correct answer at 10× cost because it looped").

## DocWrangler (Shankar et al. 2025)
Doc + output + prompt side by side; encourages **open coding** notes ("missed the date field"); **prompt improvement feature: current prompt + accumulated reviewer notes → suggested new prompt, shown as a side-by-side diff.** (≈ our GEPA reflection with human notes as feedback.)

## Pitfalls
- **Not looking at enough traces**; rare high-impact failures (<1%, e.g., wrong recipient) need volume. **Every review session includes a random sample of traces that passed all automated checks.**
- Over-relying on evaluator disagreement when evaluators are correlated (all similar LLM judges) → **include at least one rule-based evaluator** in the pool.
- Underestimating custom UIs (domain views, shortcuts, **inline diffs between prompt versions**).
