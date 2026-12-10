# `contradicts_itself`: the brain gives one answer, then the opposite

- **Status:** v1 (2026-12-10). *Added* in round 2 from a replay, not from your notes.
- **Unit:** one call.
- **Gulf:** generalization. **State:** Answer.
- **Evaluator (Phase 15):** an LLM judge over the call's brain answers, in order.

## Definition

Two brain answers in the same call say opposite things about the same fact, with nothing new from the caller in
between to justify the change.

## Fail if

- "It can be returned", then "it cannot be returned", with no new fact from the caller.
- "Give me your RIB", then "we don't need your RIB".

## Pass even if

- The caller added a fact that changes the answer. 4c61b191: "can be returned if unused", then "I tried them on",
  then "can't be returned". That is consistent.
- The second answer corrects the first and says so ("sorry, I was wrong: …"). It still fails
  `session_success` rule 2.

## Fail example

- **Round-2 replay of Imane** (`sim-20261209-205359`). The jeans can be returned, then cannot; give your RIB, then
  don't.

## Decisions on borderline cases (v1)

1. **Merge with `answers_alone`?** (taxonomy, merge candidates). The caller hears two answers either way. **Ruling:**
   keep it apart, because the fix is in a different place: the brain here, Sara there.

## Changelog

- 2026-12-10, v0: from round 2. Seen once, then 0 times in round 3.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
