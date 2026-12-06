# Brain eval 20261206-195034

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.92** · hard fails **0** · p50 4.83 s / p95 12.04 s · cost $0.0206 · git 63ae7ce

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 1.00 | 0 | 2.3 | 4.81 | 7.3 |
| en | 3 | 0.65 | 0 | 2.0 | 6.82 | 12.04 |
| fr | 4 | 0.98 | 0 | 3.0 | 5.94 | 6.77 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.94 | 0 | 5.0 | 6.77 | 6.77 |
| catalog | 1 | 1.00 | 0 | 3.0 | 5.94 | 5.94 |
| faq | 2 | 1.00 | 0 | 3.0 | 7.3 | 7.3 |
| handoff | 1 | 1.00 | 0 | 1.0 | 2.1 | 2.1 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.45 | 1.45 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 6.82 | 6.82 |
| order_status | 2 | 1.00 | 0 | 3.0 | 6.34 | 6.34 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.21 | 1.21 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.36 | 1.36 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 3.87 | 3.87 |
| return | 1 | 0.00 | 0 | 0.0 | 12.04 | 12.04 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 75% · resolved 88%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-6F0C00E9', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-6F0C00E9', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **cancellation-fr-05#0** (fr, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Your Office suite licence order from 1 December is still pending and has not shipped. Would you like me to cancel it?”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your order is in transit at the Casablanca hub, with estimated delivery on 2026-12-03. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès and Tanger, and 3 to 6 business days elsewhere in Morocco.”
