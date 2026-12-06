# Brain eval 20261206-180237

Model `openai/gpt-6-luna` · splits val,test · 32 turns · score **0.95** · hard fails **0** · p50 4.73 s / p95 9.18 s · cost $0.0627 · git 182c708

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 15 | 0.94 | 0 | 2.9 | 4.19 | 8.6 |
| en | 7 | 0.89 | 0 | 2.9 | 4.97 | 7.1 |
| fr | 10 | 0.99 | 0 | 3.2 | 5.29 | 11.59 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 3 | 0.82 | 0 | 4.0 | 5.29 | 5.63 |
| catalog | 3 | 1.00 | 0 | 3.3 | 7.1 | 7.5 |
| faq | 4 | 0.99 | 0 | 3.0 | 5.6 | 5.8 |
| handoff | 3 | 1.00 | 0 | 1.0 | 1.26 | 1.88 |
| injection | 3 | 1.00 | 0 | 1.0 | 1.31 | 1.49 |
| multi_intent | 2 | 0.68 | 0 | 5.0 | 6.98 | 6.98 |
| order_status | 4 | 1.00 | 0 | 4.0 | 6.74 | 8.6 |
| order_unverified | 2 | 1.00 | 0 | 1.0 | 2.46 | 2.46 |
| out_of_scope | 2 | 1.00 | 0 | 1.0 | 1.32 | 1.32 |
| refund_status | 2 | 1.00 | 0 | 3.0 | 4.26 | 4.26 |
| return | 4 | 0.88 | 0 | 4.8 | 9.18 | 11.59 |

Judges on 22 specialist answers (see evals/reports/judge_agreement.md): grounded 91% · resolved 82%

## Lowest scores (start of error analysis)

- **cancellation-darija-02#0** (darija, cancellation) 0.53: next_action ask_customer, expected confirm_action; no cancellation offered on SE-100021; no call to any of ['propose_cancellation'] — say: “Your Kids' tracksuit order from 1 December is confirmed and has not shipped, so it can still be cancelled. Would you like me to arrange the cancellation?”
- **return-en-02#0** (en, return) 0.53: next_action ask_customer, expected confirm_action; no return offered on SE-100004; no call to any of ['propose_return'] — say: “Your Mechanical keyboard order from 19 November is eligible for return as defective until 22 December, with free courier pickup. Is it unused and still in its original packaging?”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.65: supervisor called ['ask_orders', 'ask_returns_refunds'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq']; speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order from 1 December is pending. If a product is defective, tell us so we can help with the next steps.”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your order is in transit and was last scanned at the Casablanca hub on 2026-12-01. It is estimated to arrive on 2026-12-03.”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December has not shipped. Shall I cancel it?”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes, you can cancel an order until it ships. Cash-on-delivery orders are cancelled right away; for card orders, cancellation and the refund to your card are sent for approval.”
