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
| reviewer-strict | the refund reviewer rejected a valid proposal |
| confirm-without-proposal | the answer asks for a yes but no action was prepared |
| judge-design | the judge graded the wrong thing (missing input, or code-written answers) |
| language | Sara's reply language does not mirror the customer's |
| greeting | the generated greeting misses part of the spec (language, notice, length) |

| Date | Item | Category | What happened | Became |
|---|---|---|---|---|
| 2026-12-05 | `return-en-02` (pre-review) | gold-bug | gold asked for a new return on an item already being returned; the brain was right | planner skips items with a return |
| 2026-12-05 | `catalog-fr-01` (pre-review) | metric-bug | "3,290 DH" did not match gold "3290" | thousands separators normalized + test |
| 2026-12-05 | `faq-darija-03` (pre-review) | gold-bug | a verified caller's "can I cancel my order?" went to orders | FAQ scenarios are anonymous |
| 2026-12-05 | `multi_intent-darija-03` (pre-review) | latency | two specialists in Darija: 12 s timeout → ticket | open: Phase 4 baseline, Phase 9 |
| 2026-12-05 | `return-en-02` (second run) | latency | defective return (specialist + policy + reviewer) 12 s timeout → ticket | open |
| 2026-12-05 | `faq-darija-03`, `multi_intent-darija-03` | routing-boundary | orders / returns instead of FAQ, both defensible | your review (review-guide.md) |
| 2026-12-05 | several | length | specialists exceed `max_words`; gate trims, sometimes mid-thought | open: GEPA (Phase 9) |
| 2026-12-05 | `return-en-02` (official) | reviewer-strict | defective keyboard return prepared correctly, reviewer rejected it: "card refund method you did not specify" | open: Phase 9 (example + GEPA); maybe tell the reviewer the refund method follows the payment |
| 2026-12-05 | `return-en-02` (official, earlier run) | confirm-without-proposal | "Please confirm you want to proceed" with no `propose_return` call | open: a code check (ask to confirm ⇒ a proposal exists) or an example |
| 2026-12-05 | `return-darija-04` | metric-bug | "can’t" (curly apostrophe) did not match gold "can't" | apostrophes normalized + test |
| 2026-12-05 | judges | judge-design | the resolved judge had no data, so it passed confident wrong answers; both judges graded fixed code sentences | resolved gets the data; judges only on specialist answers; agreement 85% → 100% / 97% |
| 2026-12-05 | `return-fr-07` | routing-boundary | "return the argan oil": the order has 2 bottles; the return covers both without saying so (judge: unresolved) | open: say the quantity in the answer |
| 2026-12-05 | `faq-darija-03` | (brain) | "card cancellations are sent for approval": only the refund is | open: example for Phase 9 |
| 2026-12-05 | Live probe `gemini-4-live` (decision 0004) | latency | Sara spoke a filler before calling `ask_shop`, then a second one: answer started 9 s after the question (brain: 0.2 s) | instruction: call first, filler on pending → answer at +5.0 s (was +9.0 s); the rest is the filler's length, open: Phase 8.4 |
| 2026-12-05 | Live probe `gemini-4-live` | language | "Salam, wach la livraison gratuite l Casablanca?" (Darija with French words) → all-French answer | open: L2 dataset example + language-match metric |
| 2026-12-05 | Live probe `gemini-4-live` | greeting | greeting began with "Marhaban" (not Darija/French) and had 3 sentences | open: L2 dataset example |
| 2026-12-05 | L2 `order-darija-01#2`, `gemini-4-live` | judge-design | language judge failed "Parfait! Kif nkdar n3awnek…" because it only saw the customer's "Ah." | the judge gets all the customer's turns so far; `--rejudge` re-runs judges on a saved run |
| 2026-12-05 | L2 `order-darija-01#0`, `gemini-4-live` | greeting | greeting in near-MSA ("had el mokalama mosajjala…"), no French | open: greeting is not judged (no customer words); Phase 9 example |
| 2026-12-05 | Live split | gold-bug | split.py deals per intent; with one scenario per group it put 15 of 18 Darija scenarios in train | Live split deals per language (`live_run.split_live`) |
| 2026-12-05 | L2 harness, first model-selection run | metric-bug | turns Sara had finished waited the 40 s timeout: the monitor's flags arrive just after turn_complete, and the settle check wanted turn_complete last | settle looks at Live's own messages + test; runs restarted |

