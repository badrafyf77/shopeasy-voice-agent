# Live L2 run live-20261209-212701-gemini-4-live

Model `gemini-4-live` · splits human-darija-01 · judges True · OpenAI cost $0.0004 · git `496a817`

**Score 1.00** over 2 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 2.27 | 2.27 | 2 | ✗ 0.8 / 1.5 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (1) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 2 | 1.00 | 0 | 2.27 / 2.27 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| handoff | 2 | 1.00 | 0 | 2.27 / 2.27 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

