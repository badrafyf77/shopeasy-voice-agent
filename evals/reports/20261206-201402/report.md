# Brain eval 20261206-201402

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.95** · hard fails **0** · p50 5.4 s / p95 9.33 s · cost $0.0215 · git e47a0f6

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 1.00 | 0 | 2.3 | 4.87 | 5.96 |
| en | 3 | 0.83 | 0 | 3.3 | 5.75 | 9.33 |
| fr | 4 | 0.98 | 0 | 2.8 | 5.54 | 5.56 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 4.0 | 5.54 | 5.54 |
| catalog | 1 | 1.00 | 0 | 3.0 | 5.56 | 5.56 |
| faq | 2 | 1.00 | 0 | 3.0 | 5.4 | 5.4 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.03 | 1.03 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.08 | 2.08 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 5.75 | 5.75 |
| order_status | 2 | 1.00 | 0 | 3.0 | 5.86 | 5.86 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.19 | 1.19 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.07 | 1.07 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 5.96 | 5.96 |
| return | 1 | 0.53 | 0 | 4.0 | 9.33 | 9.33 |

Judges on 9 specialist answers (see evals/reports/judge_agreement.md): grounded 89% · resolved 78%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.53: next_action ask_customer, expected confirm_action; no return offered on SE-100004; no call to any of ['propose_return'] — say: “Your Mechanical keyboard order from 19 November is eligible for return as defective through 22 December, with free courier pickup. To arrange it, is the keyboard unused and in its original packaging?”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December is pending and can be cancelled. If you confirm, we’ll request cancellation and a 690 DH refund to your card, subject to human approval.”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your order is in transit and was last recorded at the Casablanca hub on 1 December 2026. Its estimated delivery date is 3 December 2026.”
