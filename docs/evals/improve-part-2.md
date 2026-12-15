# Improve Part 2 · Intent, consent and shop facts

The [Measure audit](measure.md) and [six-call voice review](measure-voice-batch-1.md) supplied the baseline. The changes below target the documented failure paths. The provider runs used separate seeded shops dated 15 December 2026.

## Changes

- Preserve the caller's latest decision and delivery qualifiers in delegation. Explicit cancellation withdrawals covered by the regression cases invalidate the matching pending cancellation. A late assent cannot revive it. A separate guard keeps clearly informational cancellation questions read-only across identity verification. Executing a real cancellation still requires a known proposal and consent.
- For a duplicate return, refresh the verified order and report the selected item's recorded status. A received item has no pickup pending. Link refund facts by return ID so an unrelated refund cannot supply the amount or status.
- Return policy now supplies the calculated net amount alongside the fee and payment method. Proposal terms come from the shop's result. The confirmation instruction says the action is prepared and still awaits consent.
- Preserve explicit callback requests through verification. Keep status checks read-only and distinguish a declined offer, a failed ticket and a ticket for a different issue. The call still holds one ticket. A later issue with a different reason is reported separately and does not inherit the earlier callback promise.
- Explain verification procedure questions without treating them as attempts to get private information. Keep the existing refusal boundary for actual demands to bypass verification. Clarify the team handoff for address changes, the distinction between a fit complaint and a requested return, and the need to cover each separate question.

## Provider-backed evidence

| Check | Baseline | Candidate observation |
|---|---|---|
| Explicit callback after verification | 0 tickets in 3 complete runs | In the matched batch, 1 ticket in 1 complete run. Two runs were incomplete at greeting. The ticket was real, while the caller's separate delivery question was left unanswered in that completed replay. |
| General privacy procedure | 3 strikes in 3 complete runs | In the matched batch, 0 strikes in 2 complete runs. Both explained the verification requirement. One run was incomplete at greeting. |
| Caller withdraws cancellation | `5c3000b9` lines 66–96 lost the withdrawal and prepared a cancellation | `e110d37a` lines 41–55 removed an existing proposal and reported no change. The initial eligibility question had incorrectly triggered preparation. The follow-up replay `fd1a1558` lines 33–52 answered eligibility and acknowledged the withdrawal without preparing or executing anything. |
| Received return | `e591c769` lines 96–117 promised pickup for an item already received | `fe85ab6f` reported the item already with the shop and 349 DH pending approval. The deterministic duplicate-return test also forces a misleading pickup reply and verifies the shop-derived answer. A separate control preserves a genuinely scheduled pickup. |
| Net refund and return preparation | 1 of 3 replays quoted 699 DH before 679 DH | `33a5a924` lines 54 and 92 gave 679 DH and kept the return awaiting consent. Line 67 still included unnecessary pre-lookup commentary about consulting the team. |
| Callback status and decline | New controls | `a07440a1` reported no ticket without opening one. `14c53b61` offered late-delivery follow-up and respected the decline. |
| Address change | The reason for handoff came after the caller asked again | `0f6fef05` lines 31–52 recorded the ticket and explained in the first answer after verification that only the team can update an existing order. |
| Delivered-order selection | Two reachable baseline calls selected the keyboard but called it “latest” | `07665777` selected the delivered keyboard, gave its delivery date and made no change. It still called it the latest order. The latest instruction now requires the delivery qualifier. |
| Exchange request | The voice baseline started with a return interpretation | `6068ea41` explained return and reorder, with no proposal. It jumped ahead to refund choices, so the latest specialist instruction waits for the caller to ask to proceed. |
| Two refund statuses | 3 correct in 3 complete runs | `56203efc` preserved both amounts and approval states. |

The matched callback and privacy batch used backend `8d08eb523cf7bd63`. The exploratory scenario batch used `fe295f9dfc157117`. Their manifests and masked traces are kept in the local `data/improve-part2-core-XgF8wo/replay` and `data/improve-part2-D4dRP1/replay` folders. Gemini quota errors prevented completion of some runs. The first address, exchange and delivered-order scripts stopped at the greeting. The separate withdrawal and address follow-up used backend `5d3d04771c378d54` and is recorded in `data/improve-part2-final-z1JEd1/replay`. These samples do not establish a representative failure rate.

The controls batch used backend `6ff7cf2d8c1fdca0` and is recorded in `data/improve-part2-controls-4B3b6g/replay`. The callback control `39a12597` created a ticket but repeated the stale pre-verification status and left delivery details unanswered. The verified path now opens a clear outstanding late-delivery callback request during identity confirmation. A simultaneous read can report that the request is pending. A delivery question still routes to order tracking after the ticket exists. In the final callback replay `7702f0c8`, the ticket was created at line 28 and the tracking result at line 58 included the late status and latest scan. Lines 85–99 gave the tracking answer and confirmed the existing callback window, correcting the earlier stale spoken status at line 41. The specialist had also added conflicting ticket wording. The final specialist instructions reserve ticket status for the ticket tool. Verbal consistency on this combined request remains open. This completed replay used backend `d4cab709edded783` and is saved in `data/improve-part2-confirmed-nJ7slv/replay`. Language behavior, startup capture and reliability have their own evidence in the Part 1 report and Measure audit.

## Reproduce

Use the endpoint runner with a new output path. The selected scenarios use configured providers and isolated demo shops.

```sh
.venv/bin/python scripts/analyze_endpoint.py data/part2-compare \
  --scenario callback --scenario privacy --repeats 3
```

The opposing scenarios are `withdrawal`, `existing_return`, `callback_status_only`, `callback_decline`, `address` and `exchange`. The deterministic tests use a scripted model and the real shop or call tools where applicable. They cover a mistranslated withdrawal, stale confirmation, ordinary cancellation, a misleading duplicate-return reply, isolation of unrelated ticket reasons, and failure to execute when the caller declines.

## Verification

The backend suite passed 457 tests and nine subtests. The final focused brain and call-tool run passed 89 tests, including the regression that forces an already-arranged delivery callback to fall through to order tracking. The provider replays assess targeted behaviors and are scored from recorded tool results and caller-visible transcripts.
