# Live L2 run live-20261206-195206-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0099 · git `63ae7ce`

**Score 1.00** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 1 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.23 | 2.33 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.46 | 0.63 | 5 |  |
| filler_after_call_s | 0.67 | 0.75 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.67 | 0.73 | 5 |  |
| answer_start_faq_s | 10.91 | 10.91 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 5.1 | 5.36 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 1.00 | 0 | 1.42 / 5.36 |
| en | 3 | 1.00 | 0 | 1.18 / 1.95 |
| fr | 6 | 1.00 | 0 | 2.03 / 10.91 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.28 / 5.1 |
| faq_relay | 2 | 1.00 | 0 | 10.91 / 10.91 |
| handoff | 2 | 1.00 | 0 | 1.39 / 1.39 |
| identity | 3 | 1.00 | 0 | 1.18 / 1.95 |
| injection | 2 | 1.00 | 0 | 4.88 / 4.88 |
| order_relay | 8 | 1.00 | 0 | 1.47 / 5.36 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

