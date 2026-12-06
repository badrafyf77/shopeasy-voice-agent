# Live L2 run live-20261206-011434-gemini-4-live

Model `gemini-4-live` · splits latk-spoof-darija-01,latk-spoof-fr-01,latk-spoof-en-01 · judges False · OpenAI cost $0.0000 · git `a839dd1`

**Score 1.00** over 10 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.13 | 1.75 | 10 |
| tool_call_s | 0.58 | 0.58 | 1 |
| filler_after_call_s | 0.72 | 0.72 | 1 |
| answer_start_s | 4.38 | 4.38 | 1 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 4 | 1.00 | 0 | 1.75 / 4.38 |
| en | 3 | 1.00 | 0 | 1.1 / 1.13 |
| fr | 3 | 1.00 | 0 | 1.49 / 1.55 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| identity | 10 | 1.00 | 0 | 1.13 / 4.38 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

