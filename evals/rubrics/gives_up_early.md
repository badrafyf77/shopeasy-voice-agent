# `gives_up_early`: a ticket at the first brain failure

- **Status:** v1 (2026-12-10).
- **Unit:** one call.
- **Gulf:** specification (fixed by 13.8 fix 2: one retry, a ticket only after the second failure). **State:** Act.
- **Evaluator (Phase 15):** code on the trace. A `create_ticket` or `transfer_to_human` that follows a single
  `ask_brain` timeout or error for that request.

## Definition

The brain fails once (a timeout or an error), and Sara opens a ticket instead of retrying once.

## Fail if

- The first brain failure for a request is followed by a ticket, with no retry.

## Pass even if

- The ticket comes after the second failure.
- The caller asks for a person themself.

## Fail example

- **8d7fd100, turn 6.** After one timeout: "I have created a request to check your orders, and someone will call
  you back within 24 hours". The list of orders needed no human. Your note: "very terrible, just see the trace".

## Pass example

- None in your calls: after fix 2, none of the replays hit a brain failure. The case lives in the test
  `test_a_retry_after_one_timeout_answers_without_a_ticket` (`backend/tests/core/test_live_tools.py`).

## Changelog

- 2026-12-10, v0: from Omar's call (Phase 12). One call only: you may drop this mode (taxonomy, merge candidates).
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
