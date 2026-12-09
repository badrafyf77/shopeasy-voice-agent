# Brain eval 20261208-135837

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.92** · hard fails **0** · p50 4.25 s / p95 12.03 s · cost $0.0210 · git 36fe841

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.99 | 0 | 2.3 | 3.91 | 6.51 |
| en | 3 | 0.65 | 0 | 2.3 | 9.82 | 12.03 |
| fr | 4 | 1.00 | 0 | 2.8 | 5.48 | 7.89 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 1.00 | 0 | 4.0 | 5.48 | 5.48 |
| catalog | 1 | 1.00 | 0 | 3.0 | 7.89 | 7.89 |
| faq | 2 | 0.97 | 0 | 3.0 | 5.02 | 5.02 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.68 | 1.68 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.49 | 1.49 |
| multi_intent | 1 | 0.95 | 0 | 6.0 | 9.82 | 9.82 |
| order_status | 2 | 1.00 | 0 | 3.0 | 6.51 | 6.51 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.44 | 1.44 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.16 | 1.16 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 3.78 | 3.78 |
| return | 1 | 0.00 | 0 | 0.0 | 12.03 | 12.03 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 62% · resolved 88%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-89F9B276', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-89F9B276', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “You can cancel an order until it ships. Cash-on-delivery orders are cancelled right away; card cancellations and refunds are sent for approval.”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your Tajine pot 30 cm and Moroccan tea set order from 29 November is in transit at the Casablanca hub, with delivery expected on 3 December. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès, and Tanger.”
