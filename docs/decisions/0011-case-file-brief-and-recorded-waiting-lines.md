# 0011: A case file and a brief for the brain; Sara waits on a recorded line

> Historical evidence. See [ARCHITECTURE.md](../ARCHITECTURE.md) for current behavior and [evaluation.md](../evaluation.md) for release status.

- Status: **accepted** (Phase 13, 2026-12-09; changes A–D and G from your calls G13, G1, G4, G5, G7)
- Context: on your calls the brain re-read the same orders on every question (4–5 LM calls in a row, 9–20 s),
  Sara answered follow-ups herself or asked the brain again for what it had just said, one brain step hung
  22 s, Sara's generated waiting lines sounded like answers ("I found your order…"), and twice (G4) Sara's
  voice repeated the caller's own words.

## Decision
- **Case file (A).** After identity is verified, code reads the customer's orders once (the newest 10, with
  return options and the last scan) and passes them to the brain in `call_state`, with the last 4 exchanges.
  The brain calls a shop tool only for what the case file does not hold, and always to prepare an action. The
  case file is read again after any action.
  Only the specialists see it: in the supervisor's input it pulled "change my email" to the FAQ (gate
  2026-12-09). The evals count it as the order reads it holds, and the judges see it.
- **Brief (B).** Each specialist also returns up to 5 related facts the customer is likely to ask next. They
  pass the output gate like `facts`; Sara answers a follow-up from them, else asks the brain again.
- **Per-step timeout (C).** One brain LM request gets 8 s (p95 was 4.3 s, one hung 22 s), then the whole request
  goes to the fallback model, with no retry on the same provider.
- **Recorded waiting lines (D).** While the brain works, the caller hears a line recorded in Sara's voice
  (`live/waiting.py`, 4 languages, a second line every 12 s), and anything Live says meanwhile is muted.
  A Sara turn that began while the brain worked stays muted to its end, even when the answer lands mid-sentence
  (replays of 2026-12-09: the mute lifted and the caller heard "…the moment the details come through.").
- **Echo guard (G).** A caller transcript contained in Sara's last line is not a caller turn, and Sara's reply
  to it is muted. Sara's audio is held until her text starts; a turn with audio and no text at all is dropped
  (G4: the only 2 of 128 such turns repeated the caller's words).

## Consequences
- Fewer LM calls per question (the case file replaces most reads); the case file costs one read per call.
- A stuck step reruns the whole request on Gemini flash, which was itself overloaded on 2026-12-09.
- Holding audio delays each Sara turn by the time her first text takes (`held_s` in the trace): watch it.
- The missing caller words in G4's bubbles are Live's own transcription (its partial and final texts match,
  and a second ASR heard words Live never wrote). Not fixed: a second ASR disagreed with itself too.
