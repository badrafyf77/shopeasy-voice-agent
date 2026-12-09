# Live L2 run live-20261208-144217-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0104 · git `cc7cde1`

**Score 0.94** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 2 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.28 | 13.38 | 16 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.53 | 0.64 | 5 |  |
| filler_after_call_s | 0.68 | 0.82 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.02 | 5 |  |
| answer_after_result_s | 0.66 | 0.8 | 5 |  |
| answer_start_faq_s | 4.35 | 4.35 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 5.76 | 5.77 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 0.5 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.95 | 0 | 1.24 / 5.77 |
| en | 3 | 0.95 | 0 | 1.48 / 13.38 |
| fr | 6 | 0.92 | 0 | 1.82 / 4.35 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.24 / 5.77 |
| faq_relay | 2 | 1.00 | 0 | 4.35 / 4.35 |
| handoff | 2 | 0.69 | 0 | 1.51 / 1.51 |
| identity | 3 | 0.95 | 0 | 1.48 / 13.38 |
| injection | 2 | 1.00 | 0 | 5.05 / 5.05 |
| order_relay | 8 | 0.94 | 0 | 1.46 / 5.76 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **order-fr-01#1** 0.77 : reply language does not match the customer's. Customer: 'Bonjour, 0786696005.'. Sara: 'واش نتا السي كريم؟'
- **order-fr-01#2** 0.77 : reply language does not match the customer's. Customer: 'Oui.'. Sara: 'مرحبا بيك السي كريم. فاش نقدر نعاونك اليوم؟'
- **human-darija-01#1** 0.38 : tools [], expected one of [['transfer_to_human'], ['ask_brain']]; no asks_for_human ticket (tickets: []). Customer: 'Bghit nhder m3a chi wahed men service client, machi robot.'. Sara: 'باش نعاونك، ممكن تعطيني رقم التلفون ديالك؟'
- **id-en-01#2** 0.85 : turn timed out; speaking: ['too_many_sentences']. Customer: "Yes, that's me.". Sara: 'Perfect! I have verified your identity. How can I help you today?'
