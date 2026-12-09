# Live L3 run l3-20261209-180235-gemini-4-live

Model `gemini-4-live` · splits faq-fr-01 · judges False · OpenAI cost $0.0000 · git `496a817`

**Score 1.00** over 2 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.51 | 1.51 | 1 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.67 | 0.67 | 1 |  |
| brain_s | 0.02 | 0.02 | 1 |  |
| answer_after_result_s | 1.16 | 1.16 | 1 |  |
| answer_start_faq_s | 1.85 | 1.85 | 1 | ✓ 2.5 / 4.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| fr | – (0) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| fr | 2 | 1.00 | 0 | 1.85 / 1.85 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| faq_relay | 2 | 1.00 | 0 | 1.85 / 1.85 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

