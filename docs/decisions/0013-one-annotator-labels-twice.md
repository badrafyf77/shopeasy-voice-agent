# 0013: One annotator, who labels the same items twice

- Status: **accepted** (Phase 14, 2026-12-09; your answer to Q2)
- Context: the design (§5) and plan 14.4 wanted a Moroccan friend as a second Darija annotator, so Cohen's κ
  would measure whether two people read the Darija rubrics the same way (evals book ch4, C3, C11). You work
  alone, and you are a native Darija speaker. There is no second annotator.

## Decision
- **You are the only annotator,** and your labels are the ground truth (book ch4, "benevolent dictator").
- **Agreement is you against yourself (test-retest).** You label the same 20–50 items twice:
  - at least **7 days apart** (the tool refuses a second pass that comes sooner);
  - without seeing the first pass (the tool never shows it);
  - in a different order;
  - with no LLM help (C6: an LLM shared by both passes would make them agree for the wrong reason).
- Claude picks the items (borderline ones included), computes κ per criterion, writes the sheet of the items
  whose label changed, and moderates. Claude never labels.
- When a label changed, the **rubric** is what gets fixed. Past labels are not argued over.
- Repeat with new items until **κ ≥ 0.6**, or **≥ 0.7** for labels that will train GEPA (Phase 19).
- Tool: `uv run python -m shopeasy.evals.agreement` (`label`, `report`, `anchor`).

## What this cannot catch
- **Your own taste.** Test-retest shows that you are consistent, not that other Moroccans would agree with you.
  The outside checks are the callers' "was it solved?" button (decision 0009), and real callers in Phase 17.
- A κ from one person is a **ceiling** on any judge (ch4), and a looser one than a κ between two people.

## Consequences
- Plan 14.4 and design §5 now say "you, twice" instead of "you and a friend".
- If a second Darija speaker joins later, the same tool runs with their pass as pass 2.
