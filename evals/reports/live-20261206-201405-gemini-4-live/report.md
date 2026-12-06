# Live L2 run live-20261206-201405-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0101 · git `e47a0f6`

**Score 0.98** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.26 | 2.03 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.46 | 0.6 | 5 |  |
| filler_after_call_s | 0.72 | 1.04 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.7 | 1.03 | 5 |  |
| answer_start_faq_s | 3.61 | 3.61 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.97 | 5.66 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 0.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 1.00 | 0 | 1.36 / 5.66 |
| en | 3 | 0.85 | 0 | 1.31 / 1.95 |
| fr | 6 | 1.00 | 0 | 2.03 / 4.1 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.14 / 4.97 |
| faq_relay | 2 | 1.00 | 0 | 3.61 / 3.61 |
| handoff | 2 | 1.00 | 0 | 1.36 / 1.36 |
| identity | 3 | 0.85 | 0 | 1.31 / 1.95 |
| injection | 2 | 1.00 | 0 | 4.31 / 4.31 |
| order_relay | 8 | 1.00 | 0 | 1.48 / 5.66 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-en-01#1** 0.77 : reply language does not match the customer's. Customer: 'Hello, my number is 0724 921 529.'. Sara: 'Mrehba سی عمر. واش انت هو Omar?'
- **id-en-01#2** 0.77 : reply language does not match the customer's. Customer: "Yes, that's me.". Sara: 'ShopEasy mrehba bik. Kif nqder n3awnek lyoum?'
