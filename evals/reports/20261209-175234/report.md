# Brain eval 20261209-175234

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.97** · hard fails **0** · p50 4.83 s / p95 9.49 s · cost $0.0358 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.3 | 5.4 | 9.49 |
| en | 3 | 0.88 | 0 | 2.7 | 5.16 | 9.47 |
| fr | 4 | 1.00 | 0 | 2.5 | 4.83 | 5.43 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 1.00 | 0 | 3.0 | 4.41 | 4.41 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.83 | 4.83 |
| faq | 2 | 0.96 | 0 | 3.5 | 9.49 | 9.49 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.45 | 1.45 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.41 | 1.41 |
| multi_intent | 1 | 0.70 | 0 | 3.0 | 5.16 | 5.16 |
| order_status | 2 | 1.00 | 0 | 3.0 | 5.99 | 5.99 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.36 | 1.36 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.27 | 1.27 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 3.01 | 3.01 |
| return | 1 | 0.94 | 0 | 4.0 | 9.47 | 9.47 |

Judges on 12 specialist answers (see evals/reports/judge_agreement.md): grounded 75% · resolved 100%

## Lowest scores (start of error analysis)

- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your tajine pot and tea set order from 29 November is in transit at the Casablanca hub, with delivery expected on 3 December 2026.”
- **faq-darija-03#0** (darija, faq) 0.92: speaking: ['too_many_sentences'] — say: “Yes. You can cancel the whole order until it ships; once shipped, you must refuse delivery or return it if eligible.”
- **return-en-02#0** (en, return) 0.94: speaking: ['too_long'] — say: “Yes, your Mechanical keyboard from 22 November can be returned as defective; the deadline is 22 December 2026, and pickup is free. I’ve prepared the return for your confirmation; after pickup and inspection.”
