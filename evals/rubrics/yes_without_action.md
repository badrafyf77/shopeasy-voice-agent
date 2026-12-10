# `yes_without_action`: the caller's yes goes nowhere

- **Status:** v1 (2026-12-10). *Added* in round 2 from a replay, not from your notes.
- **Unit:** one call.
- **Gulf:** generalization. **State:** Answer.
- **Evaluator (Phase 15):** code. An answer that asks "shall I…?" with no proposal prepared, or a `confirm_action`
  that returns `unknown_proposal`.

## Definition

An answer asks the caller to agree to an action ("shall I cancel it?", "would you like a callback?"), but no
action was prepared, so their yes cannot be carried out.

## Fail if

- Sara asks for a yes to an action, the caller says yes, and the action does not happen (`unknown_proposal`).
- The action that happens is not the one the caller accepted.

## Pass even if

- The question is about information, not an action ("would you like the delivery date?").
- The action is prepared and done after the yes. 91d98539, turns 7–8: "cancel and refund 8990 DH?", "OK", then
  cancelled.

## Fail example

- **Round-2 replay of Imane** (`sim-20261209-205359`). `unknown_proposal`, then "prepared with store credit", which
  nobody had chosen.

## Changelog

- 2026-12-10, v0: from round 2. Seen once, then 0 times in round 3.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
