# `waiting_talk`: the talk around a lookup

- **Unit:** one call. Fail = at least one instance.
- **Evaluator:** code (`backend/shopeasy/evals/modes/waiting_talk.py`). It flags candidates for review; it is advisory
  in the deploy gate.

## Definition

Before a lookup, Sara says one short sentence about what she will check, in the caller's language. She then stays
silent until she has the result, while the page shows progress.

## Fail if

- The introduction before a lookup is missing, repeated or longer than 14 words (a review threshold).
- Sara speaks, or recorded waiting audio plays, during the lookup.
- A waiting phrase comes with no lookup, or after the answer.

## Pass even if

- There is no introduction before a direct answer, a recap, an identity check or a confirmation.
- The page shows a loading indicator.

Check naturalness, language and promises by listening: the code only reads the transcript. Calls recorded before
lookup events existed only get the phrase checks.
