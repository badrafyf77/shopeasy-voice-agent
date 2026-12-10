# Rubrics (plan 14.1–14.2, design §5, evals book ch4)

One file per criterion. Each one says what Pass and Fail mean, precisely enough that you would give the same label
a week later, and that a judge prompt can be built from it in Phase 15.

| File | What it judges | Unit | Who can label it |
|---|---|---|---|
| [`session_success.md`](session_success.md) | did the call achieve the caller's goal? | call | you |
| one file per failure mode of [`../taxonomy.md`](../taxonomy.md) | one way ShopEasy fails | call (any instance = Fail) | you |
| [`wrong_language.md`](wrong_language.md), [`darija_unnatural.md`](darija_unnatural.md) | the two Darija criteria of note #3 | one Sara line | you only (native speaker) |

**How to read a rubric:**
- **Status.** Every file is v1 (2026-12-10): drafted by Claude from your notes, traces and labels, its borderline
  questions settled at your go. The rubric file is yours to change, not Claude's.
- **Decision rules** settle the borderline cases. A new borderline case gets a new rule, and a new example.
- **Examples** quote real lines from your 8 calls (`data/logs/calls/`, ids are the first 8 characters) or the
  round-3 replays (`evals/reports/sim-20261209-210247-gemini-4-live`), with an English gloss.
- **Changelog** at the end: every change and why (C9). A ruling you make on a disagreement goes there too.
  Never fix a rubric by majority vote (ch4).

**Ground truth (plan 14.5, decision 0013):** only your labels:
- your review labels in `/manager` (`data/reviews.jsonl`);
- your Darija labels in `evals/agreement/round-1/pass-1.jsonl` (the gold Darija set, decision 0013);
- your rows in `evals/datasets/relabels.jsonl`.

Claude's earlier labels are marked `"status": "draft"` and are never used as truth (C1, D17).

**In the review page:** the failure modes are tags under the Pass/Fail buttons, on a Pass too (style modes do not
fail the session). A tag means "at least one instance of this mode in the call". The list of tags is the list of files in this folder.
