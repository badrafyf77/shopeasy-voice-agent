# Brain eval 20261208-144036

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.90** · hard fails **0** · p50 7.01 s / p95 12.03 s · cost $0.0217 · git cc7cde1

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 1.00 | 0 | 2.3 | 7.01 | 7.48 |
| en | 3 | 0.90 | 0 | 3.3 | 7.77 | 11.41 |
| fr | 4 | 0.75 | 0 | 2.2 | 9.51 | 12.03 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 1.00 | 0 | 5.0 | 9.51 | 9.51 |
| catalog | 1 | 0.00 | 0 | 0.0 | 12.03 | 12.03 |
| faq | 2 | 1.00 | 0 | 3.0 | 7.25 | 7.25 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.85 | 1.85 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.66 | 2.66 |
| multi_intent | 1 | 0.70 | 0 | 4.0 | 7.77 | 7.77 |
| order_status | 2 | 1.00 | 0 | 3.0 | 7.48 | 7.48 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 3.24 | 3.24 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 3.26 | 3.26 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 7.01 | 7.01 |
| return | 1 | 1.00 | 0 | 5.0 | 11.41 | 11.41 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 88% · resolved 88%

## Lowest scores (start of error analysis)

- **catalog-fr-01#0** (fr, catalog) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-4A5E8F48', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-4A5E8F48', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your Tajine pot 30 cm and Moroccan tea set order from 29 November is in transit from the Casablanca hub; delivery is expected by 03 December 2026.”
