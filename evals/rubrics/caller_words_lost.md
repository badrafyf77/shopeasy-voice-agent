# `caller_words_lost`: the caller's words are missing from their bubble

- **Status:** v1 (2026-12-10).
- **Unit:** one call. **Needs the audio**: only the audio shows what was really said.
- **Gulf:** application (Live's transcription). **State:** Hear.
- **Evaluator (Phase 15):** none yet. You listen to the left ear of the call audio and compare it with the
  transcript. Phase 17 decides whether a second ASR is worth it.

## Definition

The caller said words that are not in their transcript line, so the brain and the log never saw them.

## Fail if

- In the audio, a caller phrase that carries meaning (a number, a product, a request) is missing from the
  transcript.

## Pass even if

- Only filler is missing ("euh", "ah"), or a few words with nothing in them.
- The words are there with different spelling.

## Fail example

- **cc2fd7a0.** Your note: "part of the text i said didn't shows up". Which turn is not written down. The audio of
  that call shows it.

## Decisions on borderline cases (v1)

1. **Sara answered the lost words anyway** (she heard the audio, and only the text lost them). **Ruling:** still a
   Fail. The brain, the case file and the log work from the text.

## Changelog

- 2026-12-10, v0: from your G4 note.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
