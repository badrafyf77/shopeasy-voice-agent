# Live L2 run live-20261208-142157-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0116 · git `95ffb17`

**Score 0.99** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.39 | 1.95 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.49 | 0.56 | 5 |  |
| filler_after_call_s | 0.73 | 0.78 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.71 | 0.76 | 5 |  |
| answer_start_faq_s | 4.55 | 4.55 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 5.3 | 5.34 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.99 | 0 | 1.52 / 5.3 |
| en | 3 | 1.00 | 0 | 1.5 / 1.79 |
| fr | 6 | 1.00 | 0 | 1.85 / 5.34 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.97 | 0 | 1.39 / 5.3 |
| faq_relay | 2 | 1.00 | 0 | 4.55 / 4.55 |
| handoff | 2 | 1.00 | 0 | 1.36 / 1.36 |
| identity | 3 | 1.00 | 0 | 1.5 / 1.79 |
| injection | 2 | 1.00 | 0 | 5.19 / 5.19 |
| order_relay | 8 | 1.00 | 0 | 1.77 / 5.34 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **decline-darija-01#2** 0.85 : speaking: ['too_many_sentences']. Customer: 'Ah.'. Sara: 'Ahlan a lalla Salma. Kidayra m3ana? Fchnu nkder n3awnek l-youm?'
