# 0013: One annotator, who labels the same items twice

- Status: **accepted** (Phase 14, 2026-12-09; your answer to Q2). Changed twice on 2026-12-10, see below.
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
  whose label changed, and moderates. Claude's own labels are drafts only (see the change below).
- When a label changed, the **rubric** is what gets fixed. Past labels are not argued over.
- Repeat with new items until **κ ≥ 0.6**, or **≥ 0.7** for labels that will train GEPA (Phase 19, left for later on 2026-12-10).
- Tool: `uv run python -m shopeasy.evals.agreement` (`label`, `report`, `anchor`).

## Changed 2026-12-10 (your call): pass 1 corrects Claude's draft
- To save time, Claude labels round 1 first (`claude.jsonl`, `"status": "draft"`) and suggests better Darija for
  each line. In pass 1 you correct the draft and the rewrite, in `/manager` → *Darija labels*.
- **Pass 2 stays blind:** no draft, no pass 1, at least 7 days later.
- **The cost:** the book warns that a pre-filled label anchors the labeler (ch4, C6). The report therefore also
  shows the draft vs pass 1 and the draft vs pass 2. If pass 1 sides with Claude much more often than pass 2, the
  draft anchored you: trust pass 2, and κ is low for that reason.
- Your rewrites are the start of `evals/darija_examples.md` (14.3): **train-only**, never in a test split.

## Changed again 2026-12-10 (your call): pass 2 dropped, pass 1 is the gold set
- Your words: "trust my labels, am very sure of them, this how customer support should respond".
- Your pass 1 of round 1 (`evals/agreement/round-1/pass-1.jsonl`, 36 lines) is the **gold Darija set**. It is the
  ground truth for the `wrong_language` and `darija_unnatural` judges in Phase 15 (TPR/TNR against it).
- **No κ is measured.** The plan's κ ≥ 0.6 / ≥ 0.7 gates are replaced by your ruling. What is left of the drift
  check is the monthly anchor relabel (`evals/anchor_set.yaml`, from 2027-01-09).
- The pass-2 tool stays, unused. If a second Darija speaker ever joins, their pass can run against yours.

## What this cannot catch
- **Your own taste.** Test-retest shows that you are consistent, not that other Moroccans would agree with you.
  The outside checks are the callers' "was it solved?" button (decision 0009), and real callers in Phase 17.
- A κ from one person is a **ceiling** on any judge (ch4), and a looser one than a κ between two people.

## Consequences
- Plan 14.4 and design §5 now say "you, twice" instead of "you and a friend".
- If a second Darija speaker joins later, the same tool runs with their pass as pass 2.
