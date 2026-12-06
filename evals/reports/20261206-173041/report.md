# Brain eval 20261206-173041

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.93** · hard fails **0** · p50 5.21 s / p95 8.54 s · cost $0.0209 · git 3257d60

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.3 | 5.21 | 6.52 |
| en | 3 | 0.72 | 0 | 3.0 | 7.57 | 8.54 |
| fr | 4 | 0.98 | 0 | 3.0 | 6.46 | 7.95 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 5.0 | 6.46 | 6.46 |
| catalog | 1 | 1.00 | 0 | 3.0 | 7.95 | 7.95 |
| faq | 2 | 0.97 | 0 | 3.0 | 5.34 | 5.34 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.53 | 1.53 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.33 | 2.33 |
| multi_intent | 1 | 0.70 | 0 | 4.0 | 8.54 | 8.54 |
| order_status | 2 | 1.00 | 0 | 3.0 | 6.52 | 6.52 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.64 | 1.64 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.4 | 1.4 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 4.85 | 4.85 |
| return | 1 | 0.47 | 0 | 4.0 | 7.57 | 7.57 |

Judges on 9 specialist answers (see evals/reports/judge_agreement.md): grounded 100% · resolved 89%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.47: next_action none, expected confirm_action; no return offered on SE-100004; no call to any of ['propose_return']; speaking: ['too_many_sentences', 'too_long'] — say: “Yes. Your Mechanical keyboard order from 19 November is eligible as defective through 22 December 2026, with free courier pickup.”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your Tajine pot and Moroccan tea set order from 29 November is in transit, last recorded at the Casablanca hub on 1 December. Delivery is expected by 3 December.”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December 2026 is currently pending. It can be cancelled if you confirm; the 690 DH card refund would require approval.”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes. You can cancel until the order is shipped: cash-on-delivery orders are cancelled right away, while card cancellations are sent for refund approval.”
