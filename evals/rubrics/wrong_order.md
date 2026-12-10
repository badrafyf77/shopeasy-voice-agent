# `wrong_order`: the brain picks an order the caller did not mean

- **Status:** v1 (2026-12-10).
- **Unit:** one call.
- **Gulf:** specification (fixed by 13.8 fix 4). **State:** Select.
- **Evaluator (Phase 15):** code on golden cases: the selected `order_id` against the scenario's expected order.
  On real calls, a judge with the caller's words and the customer's orders.

## Definition

The caller describes an order (the last one, the one that arrived, the phone), and the brain answers about another
one.

## Fail if

- The selected order contradicts what the caller said about it: delivered vs not, the product, the date.

## Pass even if

- Several orders match, and Sara asks which one.
- The caller's description fits only the order that was chosen.

## Fail example

- **91d98539, turn 4.** "My last order, when it arrived I didn't like its packaging": the brain chose the ZenBook
  ordered on 7 December, which had not shipped.

## Pass example

- **Replay cli-56ee (Karim), turn 3.** "My last order, I don't want it any more" (nothing about it having arrived):
  the ZenBook, then a cancellation, because it had not shipped.

## Changelog

- 2026-12-10, v0: from Karim's call (Phase 12). One call only: you may drop this mode.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
