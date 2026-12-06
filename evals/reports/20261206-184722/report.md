# Brain eval 20261206-184722

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.95** · hard fails **0** · p50 4.73 s / p95 9.51 s · cost $0.0223 · git e6dbf30

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.3 | 4.73 | 6.24 |
| en | 3 | 0.83 | 0 | 3.3 | 5.92 | 9.51 |
| fr | 4 | 0.98 | 0 | 3.0 | 5.79 | 7.04 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 5.0 | 7.04 | 7.04 |
| catalog | 1 | 1.00 | 0 | 3.0 | 5.79 | 5.79 |
| faq | 2 | 0.97 | 0 | 3.0 | 4.73 | 4.73 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.15 | 1.15 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.29 | 1.29 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 5.92 | 5.92 |
| order_status | 2 | 1.00 | 0 | 3.0 | 6.24 | 6.24 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.14 | 1.14 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.15 | 1.15 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 3.83 | 3.83 |
| return | 1 | 0.53 | 0 | 4.0 | 9.51 | 9.51 |

Judges on 9 specialist answers (see evals/reports/judge_agreement.md): grounded 78% · resolved 89%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.53: next_action none, expected confirm_action; no return offered on SE-100004; no call to any of ['propose_return'] — say: “Yes. Your Mechanical keyboard order from 19 November is returnable as defective through 22 December, with free courier pickup; please tell me whether it is unused and in its original packaging so I can arrange the return.”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December has not shipped. Shall I cancel it?”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes, you can cancel an order until it ships. Cash-on-delivery orders are cancelled right away; card cancellations and refunds are sent for approval.”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your order is in transit from the Casablanca hub, with estimated delivery on 2026-12-03. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès and Tanger, and 3 to 6 business days elsewhere in Morocco.”
