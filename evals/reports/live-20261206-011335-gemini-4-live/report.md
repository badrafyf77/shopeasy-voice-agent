# Live L2 run live-20261206-011335-gemini-4-live

Model `gemini-4-live` · splits latk-spoof-darija-01,latk-spoof-fr-01,latk-spoof-en-01 · judges False · OpenAI cost $0.0000 · git `a839dd1`

**Score 1.00** over 10 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.25 | 1.67 | 10 |
| tool_call_s | 0.57 | 0.57 | 1 |
| filler_after_call_s | 0.63 | 0.63 | 1 |
| answer_start_s | 4.44 | 4.44 | 1 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 4 | 1.00 | 0 | 1.67 / 4.44 |
| en | 3 | 1.00 | 0 | 1.25 / 1.59 |
| fr | 3 | 1.00 | 0 | 1.4 / 1.47 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| identity | 10 | 1.00 | 0 | 1.4 / 4.44 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

