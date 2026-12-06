# Brain eval 20261206-144806

Model `openai/gpt-6-luna` · splits val,test · 32 turns · score **0.99** · hard fails **0** · p50 4.28 s / p95 9.41 s · cost $0.0650 · git bd54c31

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 15 | 0.99 | 0 | 2.8 | 4.07 | 5.87 |
| en | 7 | 0.96 | 0 | 3.0 | 4.97 | 9.4 |
| fr | 10 | 0.99 | 0 | 3.4 | 4.28 | 9.85 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 3 | 1.00 | 0 | 4.7 | 5.86 | 7.16 |
| catalog | 3 | 1.00 | 0 | 3.3 | 4.26 | 6.77 |
| faq | 4 | 0.99 | 0 | 3.0 | 4.89 | 5.52 |
| handoff | 3 | 1.00 | 0 | 1.0 | 1.29 | 1.7 |
| injection | 3 | 1.00 | 0 | 1.0 | 1.69 | 1.71 |
| multi_intent | 2 | 0.82 | 0 | 4.5 | 5.1 | 5.1 |
| order_status | 4 | 1.00 | 0 | 3.8 | 5.66 | 7.6 |
| order_unverified | 2 | 1.00 | 0 | 1.0 | 1.76 | 1.76 |
| out_of_scope | 2 | 1.00 | 0 | 1.0 | 1.4 | 1.4 |
| refund_status | 2 | 1.00 | 0 | 3.0 | 4.08 | 4.08 |
| return | 4 | 0.98 | 0 | 5.2 | 9.41 | 9.85 |

Judges on 22 specialist answers (see evals/reports/judge_agreement.md): grounded 82% · resolved 95%

## Lowest scores (start of error analysis)

- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your order is in transit and was last recorded at the Casablanca hub on 1 December 2026. Its estimated delivery date is 3 December 2026.”
- **return-fr-01#0** (fr, return) 0.94: speaking: ['too_many_sentences'] — say: “Yes, the perfume can be returned; it must be picked up by 2026-12-06. The pickup fee is 20 DH, leaving 570 DH as store credit after inspection.”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes. You can cancel your order until it ships; cash-on-delivery orders are cancelled right away, while card cancellations and refunds are sent for approval.”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order from 1 December is pending, and payment was received. If a product arrives faulty, contact us to arrange a return or replacement.”
