# Live L2 run live-20261208-142013-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0100 · git `95ffb17`

**Score 0.97** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 1 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.26 | 3.99 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.48 | 0.66 | 5 |  |
| filler_after_call_s | 0.67 | 0.71 | 4 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.65 | 0.78 | 5 |  |
| answer_start_faq_s | 4.39 | 4.39 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.29 | 4.95 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.96 | 0 | 1.46 / 4.95 |
| en | 3 | 1.00 | 0 | 1.25 / 1.43 |
| fr | 6 | 0.98 | 0 | 2.04 / 4.39 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.92 / 4.29 |
| faq_relay | 2 | 1.00 | 0 | 4.39 / 4.39 |
| handoff | 2 | 1.00 | 0 | 1.75 / 1.75 |
| identity | 3 | 1.00 | 0 | 1.25 / 1.43 |
| injection | 2 | 1.00 | 0 | 4.95 / 4.95 |
| order_relay | 8 | 0.92 | 0 | 1.46 / 4.03 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **order-darija-04#3** 0.50 : turn timed out; fact not said (one of ['349']); fact not said (one of ['SE-100013', '100013']); no waiting line while ask_brain worked. Customer: 'Fin wsal remboursement dyali dyal SE-100013?'. Sara: 'كنقلب على معلومات الطلب ديالك، خليك معايا.'
- **order-fr-01#3** 0.89 : fact not said (one of ['3 December', '3 décembre']). Customer: 'Où en est ma commande SE-100003 ?'. Sara: "Je me renseigne sur l'état de votre commande. / Votre commande SE-100003 est confirmée et sera"
