# `lookup_per_followup`: a follow-up needs a new slow lookup

- **Status:** v1 (2026-12-10).
- **Unit:** one call.
- **Gulf:** specification (fixed by A, the case file, and B, the brief). **State:** Answer.
- **Evaluator (Phase 15):** code. A second `ask_brain` on the same order or topic whose answer adds nothing that the
  first lookup's tools did not already return.

## Definition

The caller asks a follow-up about the same order or topic, and Sara must ask the brain again, because the first
answer only held what was asked, though the tools had already returned the rest.

## Fail if

- A new `ask_brain` answers a follow-up (a date, a refund method, a deadline, a policy detail) on the same order or
  topic, and the first lookup's tool outputs already had it.

## Pass even if

- The follow-up needs an action or a confirmation: a cancellation, a refund, a ticket. That is a new step.
- The follow-up is a new topic, or the caller adds a fact that changes the answer ("I tried them on").
- The data needed was never fetched, because nobody could have guessed it would be asked.

## Fail examples

- **692b49a0, turns 4–5.** "When will my money come?", then "will it go back to my card?". Two more lookups (12.2 s
  and 5.0 s) about the refunds the first lookup had already found. Your note: "the brain should give sara all the
  infos it needs".
- **4c61b191, turn 4.** "I tried them on but they're new": a new 10 s lookup for the return policy that the first
  answer had already used. Your note: "it just looks for the policies when i ask, then i ask again a similar
  question, and it says again it will look up".

## Pass examples

- **Replay cli-56ee (Karim), turn 4.** A new `ask_brain` to prepare the cancellation: an action, so Pass.

## Decisions on borderline cases (v1)

1. **4c61b191, turn 4: the caller added a fact** ("I tried them on"). Under the rule above that is a new fact, so
   Pass. Your note counted it as a Fail. **Ruling:** Fail when the first lookup already had the rule that decides the
   new fact (here, "unused and in the original packaging").

## Changelog

- 2026-12-10, v0: from your notes on G5 and G7.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
