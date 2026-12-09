# Brain eval 20261208-174139

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.94** · hard fails **0** · p50 5.3 s / p95 8.9 s · cost $0.0265 · git 4ddb36d

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.88 | 0 | 3.0 | 5.3 | 6.92 |
| en | 3 | 0.98 | 0 | 4.0 | 7.11 | 8.9 |
| fr | 4 | 1.00 | 0 | 2.8 | 5.71 | 5.81 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 1.00 | 0 | 4.0 | 5.71 | 5.71 |
| catalog | 1 | 1.00 | 0 | 3.0 | 5.81 | 5.81 |
| faq | 2 | 1.00 | 0 | 3.0 | 4.89 | 4.89 |
| handoff | 1 | 0.27 | 0 | 4.0 | 6.92 | 6.92 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.8 | 2.8 |
| multi_intent | 1 | 0.95 | 0 | 6.0 | 7.11 | 7.11 |
| order_status | 2 | 1.00 | 0 | 3.5 | 6.16 | 6.16 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.68 | 1.68 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.64 | 1.64 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 4.36 | 4.36 |
| return | 1 | 1.00 | 0 | 5.0 | 8.9 | 8.9 |

Judges on 10 specialist answers (see evals/reports/judge_agreement.md): grounded 80% · resolved 80%

## Lowest scores (start of error analysis)

- **handoff-darija-04#0** (darija, handoff) 0.27: supervisor called ['ask_returns_refunds'], expected ['hand_off']; handoff reason None, expected policy_exception; next_action ask_customer, expected handoff — say: “Your mechanical keyboard order from 19 November is outside the return window, so it can’t be accepted as a standard return; only defective items can be returned within 30 days, with free pickup. Is it defective?”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your tajine pot and tea set order is in transit at the Casablanca hub, with delivery expected on 03 December 2026. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès, and Tanger.”
