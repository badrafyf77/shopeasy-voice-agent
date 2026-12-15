# Live L2 run live-20261215-031931-gemini-4-live

Model `gemini-4-live` · splits phase18-callback · judges False · OpenAI cost $0.0000 · git `329e9a3`

**Score 1.00** over 5 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.11 | 1.58 | 4 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.46 | 0.46 | 1 |  |
| brain_s | 0.38 | 0.38 | 1 |  |
| answer_after_result_s | 0.61 | 0.61 | 1 |  |
| answer_start_orders_s | 1.47 | 1.47 | 1 | ✓ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| en | – (0) | 1.0 (1) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| en | 5 | 1.00 | 0 | 1.11 / 1.58 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| handoff | 5 | 1.00 | 0 | 1.11 / 1.58 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0
