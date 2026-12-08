# 0010: The brain checks the customer's yes before any action

- Status: **accepted** (Phase 13, 2026-12-08; the design is your call)
- Context: in 2 local voice calls the customer answered "which order?" with "the djellaba one", and Sara took it
  for a yes and cancelled. The code only checked that the customer had spoken after the offer, not what they said.
  A word list was rejected: no regex or keyword rules on user text (ARCHITECTURE §8).

## Decision
- When Sara calls `confirm_action(proposal_id, true)`, code asks the brain first: one `dspy.Predict`
  (`CheckConfirmation`) over the action, the offer and what was said since it, with one output, `confirmed`.
- Only `confirmed = True` runs the action. False, an error or no answer in 10 s gives `needs_confirmation`:
  nothing runs, the proposal stays open, Sara asks a yes/no question, and a new customer turn is required.
- A "no" from Sara (`confirmed=false`) drops the proposal as before, with no check: nothing can run.
- The step uses the brain's model with reasoning effort `none` (the rest of the brain stays on `low`).
  Its calls count in the per-call LM budget. The trace has a `confirm_check` event.

## Measured (2026-12-08, `gpt-6-luna`)
- 17 Darija, French and English cases, twice, effort `none`: 34/34; p50 1.6 s, p90 2.8 s, max 3.9 s.
- The jellaba voice call, 3 replays with effort `low`: nothing cancelled before "iyeh, lghiha"
  (the check refused "dyal jellaba" in 2 of them; the 3rd asked which order first).

## Consequences
- Every cancellation, return or refund waits a few seconds more. A wrong "False" costs one repeated question.
- It is a model's judgment, not a proof: add each wrong verdict from real calls to the cases, and optimize the
  step with the rest of the brain (Phase 19).
- L2/L3 fixture scenarios answer the check with "yes": they test Sara, not the check.
