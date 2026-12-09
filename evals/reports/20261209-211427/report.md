# Brain eval 20261209-211427

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.96** · hard fails **0** · p50 4.61 s / p95 12.87 s · cost $0.0349 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.2 | 3.99 | 12.87 |
| en | 3 | 0.88 | 0 | 2.7 | 5.12 | 8.21 |
| fr | 4 | 0.98 | 0 | 2.5 | 4.62 | 6.17 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 3.0 | 4.61 | 4.61 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.62 | 4.62 |
| faq | 2 | 0.96 | 0 | 3.5 | 12.87 | 12.87 |
| handoff | 1 | 1.00 | 0 | 1.0 | 2.72 | 2.72 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.32 | 1.32 |
| multi_intent | 1 | 0.70 | 0 | 3.0 | 5.12 | 5.12 |
| order_status | 2 | 1.00 | 0 | 2.5 | 5.54 | 5.54 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.3 | 1.3 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.34 | 1.34 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 3.93 | 3.93 |
| return | 1 | 0.94 | 0 | 4.0 | 8.21 | 8.21 |

Judges on 12 specialist answers (see evals/reports/judge_agreement.md): grounded 75% · resolved 100%

## Lowest scores (start of error analysis)

- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your Tajine pot and Moroccan tea set order from 29 November is in transit from the Casablanca hub, with delivery expected on 3 December. That is about four days after ordering.”
- **faq-darija-03#0** (darija, faq) 0.92: speaking: ['too_many_sentences', 'too_long'] — say: “Yes. You can cancel the whole order until it ships; once shipped, you can refuse delivery or return it if eligible.”
- **return-en-02#0** (en, return) 0.94: speaking: ['too_many_sentences'] — say: “Yes, your Mechanical keyboard from 19 November can be returned as defective until 22 December, with free pickup. Shall I start the return?”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December has not shipped. Would you like me to cancel it?”
