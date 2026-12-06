# Brain eval 20261206-151931

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.93** · hard fails **0** · p50 4.31 s / p95 6.69 s · cost $0.0213 · git 54634ad

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.5 | 5.53 | 5.93 |
| en | 3 | 0.72 | 0 | 2.3 | 4.13 | 6.69 |
| fr | 4 | 0.98 | 0 | 2.8 | 4.54 | 4.68 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 4.0 | 4.54 | 4.54 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.68 | 4.68 |
| faq | 2 | 0.97 | 0 | 3.0 | 5.53 | 5.53 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.33 | 1.33 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.91 | 1.91 |
| multi_intent | 1 | 0.70 | 0 | 3.0 | 4.13 | 4.13 |
| order_status | 2 | 1.00 | 0 | 3.5 | 5.93 | 5.93 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 2.22 | 2.22 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.34 | 1.34 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 3.6 | 3.6 |
| return | 1 | 0.47 | 0 | 3.0 | 6.69 | 6.69 |

Judges on 9 specialist answers (see evals/reports/judge_agreement.md): grounded 67% · resolved 78%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.47: next_action none, expected confirm_action; no return offered on SE-100004; no call to any of ['propose_return']; speaking: ['too_many_sentences', 'too_long'] — say: “Yes. Your Mechanical keyboard order from 19 November is eligible because defective items can be returned within 30 days of delivery, through 22 December, with free courier pickup.”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your order is in transit and was last recorded at the Casablanca hub on 1 December 2026. It is estimated to arrive on 3 December 2026.”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December is still pending and has not shipped. Would you like me to cancel it?”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes, you can cancel an order before it ships. Cash-on-delivery orders are cancelled right away; cancellation of card orders and the refund to your card are sent for approval.”
