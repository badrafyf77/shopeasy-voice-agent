# Phase 4 review tasks

> Historical Phase 4 workflow. See the [runbook](../runbook.md#2-weekly-review-of-real-calls-l4) and [Measure](measure.md) for current review and calibration.

> **Done by Claude on 2026-12-05 at your request** (scenario review, notes marked `Reviewed by Claude`; 40 labels with `labeler: claude`, incl. 8 synthetic negatives). A native speaker's pass on the Darija scenarios and ~15 labels would still make the baseline stronger; the steps below still work for that.

## 1. Review the 60 scenarios (plan 4.3, ~1.5 h)

File: `evals/datasets/brain_scenarios.yaml`. The gold (`gold_*`) was computed from the seeded shop with the
real rules; the customer's words and the English request were written by `gpt-6.1-terra`. For each scenario:

1. **Words**: would a Moroccan customer say this on the phone? Fix the Darija freely (spelling, French mixed
   in, Arabic script). Keep order numbers and product names.
2. **request_en**: is it what Sara would pass on? Faithful, English, no added facts.
3. **Gold**: is it what a good support agent would do? Change it when it is wrong, and say why in `notes`.
   Use `gold_alt_supervisor` for a second acceptable routing.

Start with these:

| Scenario | Why |
|---|---|
| `return-darija-03`, `faq-darija-05`, `return-darija-05`, `handoff-darija-05` | a word mixes Latin and Arabic letters (`وPowerMax`, `nstaفسer`, `nرجع`, `nstفسر`) |
| `faq-darija-03` | "I placed an order, can I cancel it?": the brain asked for identity (orders), gold says FAQ. Boundary case (book C3): keep FAQ, add `gold_alt_supervisor: [[ask_orders]]`, or reword as a general question |
| `multi_intent-darija-03` | "my product is defective, what can I do?": the brain asked Returns & Refunds, gold says FAQ. Probably add `[ask_orders, ask_returns_refunds]` as an alternative |
| `handoff-darija-04` (policy exception) | could also be "explain the policy" (Returns & Refunds); gold says hand-off (ARCHITECTURE reason 4) |

When done:

```bash
uv run python -m shopeasy.evals.split evals/datasets/brain_scenarios.yaml --freeze
```

## 2. Label ~40 brain answers (plan 4.7, ~45 min)

```bash
uv run python -m shopeasy.evals.label evals/reports/<latest run>/results.jsonl
```

For each answer: **grounded** (every shop fact is in the looked-up data) and **resolved** (it answers, or takes
the right next step), then one line saying why. Stop anytime with `q`; it resumes where you left off.
Labels go to `evals/datasets/judge_labels.jsonl`.

Then tell me, and I run (paid, already approved): the judge agreement check and the official baseline on
the reviewed set.
