# `gate_cut`: an answer is cut in the middle

- **Status:** v1 (2026-12-10). *Added* in round 2, not from your notes.
- **Unit:** one call.
- **Gulf:** application. **State:** Gate.
- **Evaluator (Phase 15):** code. A gated answer that ends mid-number or mid-sentence, compared with the brain's
  full answer.

## Definition

The output gate's length cut breaks an answer inside a fact, so the caller hears a broken number or sentence.

## Fail if

- The spoken answer stops inside a number, a date or a clause the brain's answer had in full: "…and the 8."
  instead of "8,990 DH".

## Pass even if

- The gate drops a whole sentence and keeps the facts whole.

## Fail example

- **Round 2** (fixed): the gate cut at the comma of "8,990", so the caller heard "…and the 8.".

## Decisions on borderline cases (v1)

1. **91d98539, turn 7: the last line is «بان الطلب مازال» ("since the order is still…"), cut off.** That is
   probably Live being interrupted when the caller spoke, not the gate. **Ruling:** no tag, since a cut caused by a
   barge-in is normal on a phone call.

## Changelog

- 2026-12-10, v0: from round 2.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
