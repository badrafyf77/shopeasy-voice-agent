# Failure log (book C1, C8)

Every brain or call failure worth keeping: input, what we wanted, what happened, the category, and the
example it became. Categories grow until no new ones appear (theoretical saturation).

| Category | Meaning |
|---|---|
| latency | correct path, too slow (timeout or > target) |
| routing-boundary | defensible routing that differs from gold: decide the gold, document it (C3) |
| length | the answer is longer than the speaking limit, so the gate trims it |
| gold-bug | the scenario's gold was wrong; fixed in the planner or by review |
| metric-bug | the metric scored a right answer wrong |

| Date | Item | Category | What happened | Became |
|---|---|---|---|---|
| 2026-12-05 | `return-en-02` (pre-review) | gold-bug | gold asked for a new return on an item already being returned; the brain was right | planner skips items with a return |
| 2026-12-05 | `catalog-fr-01` (pre-review) | metric-bug | "3,290 DH" did not match gold "3290" | thousands separators normalized + test |
| 2026-12-05 | `faq-darija-03` (pre-review) | gold-bug | a verified caller's "can I cancel my order?" went to orders | FAQ scenarios are anonymous |
| 2026-12-05 | `multi_intent-darija-03` (pre-review) | latency | two specialists in Darija: 12 s timeout → ticket | open: Phase 4 baseline, Phase 9 |
| 2026-12-05 | `return-en-02` (second run) | latency | defective return (specialist + policy + reviewer) 12 s timeout → ticket | open |
| 2026-12-05 | `faq-darija-03`, `multi_intent-darija-03` | routing-boundary | orders / returns instead of FAQ, both defensible | your review (review-guide.md) |
| 2026-12-05 | several | length | specialists exceed `max_words`; gate trims, sometimes mid-thought | open: GEPA (Phase 9) |
