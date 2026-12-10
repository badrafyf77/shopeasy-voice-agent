# `echo`: Sara speaks the caller's words back

- **Status:** v1 (2026-12-10).
- **Unit:** one call. **Needs the audio** (text replays cannot show it).
- **Gulf:** application (Live). **State:** Speak.
- **Evaluator (Phase 15):** code on the trace. A caller line that repeats a Sara line word for word, or a Sara line
  that repeats the caller's, plus your ear on the audio.

## Definition

Sara's voice says what the caller just said, then stops and says her own text. Or the transcript mixes the two
sides: Sara's sentence appears as the caller's.

## Fail if

- In the audio, Sara repeats the caller's words.
- The transcript gives the caller a line that is word for word Sara's previous line.

## Pass even if

- Sara quotes a word back on purpose to confirm it: "the Redmi Note 14, right?"

## Fail example

- **cc2fd7a0, turn 10.** The caller's line is word for word Sara's turn-9 answer («الأجهزة الإلكترونية فيها ضمان
  ديال 12 شهر…»), and Sara answers it with «واش بغيتي نساعدك». Your note: "sara speaks sometimes what i just said,
  then suprisnly stops and speaks her text".

## Decisions on borderline cases (v1)

1. **Is the turn-10 line an echo (Sara's audio heard by the microphone) or a transcription mix-up?** The audio of
   cc2fd7a0 decides. **Ruling:** both count as this mode, since the fix is in the same place (G: the echo guard).

## Changelog

- 2026-12-10, v0: from your G4 note.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
