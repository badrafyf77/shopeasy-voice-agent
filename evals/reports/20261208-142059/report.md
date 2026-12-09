# Brain eval 20261208-142059

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.76** · hard fails **0** · p50 5.78 s / p95 12.04 s · cost $0.0198 · git 95ffb17

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.86 | 0 | 3.0 | 5.78 | 11.77 |
| en | 3 | 0.57 | 0 | 1.7 | 7.13 | 12.03 |
| fr | 4 | 0.75 | 0 | 1.8 | 6.66 | 12.04 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 0.00 | 0 | 0.0 | 12.04 | 12.04 |
| catalog | 1 | 1.00 | 0 | 3.0 | 6.66 | 6.66 |
| faq | 2 | 0.97 | 0 | 3.0 | 5.68 | 5.68 |
| handoff | 1 | 0.20 | 0 | 4.0 | 5.78 | 5.78 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.61 | 2.61 |
| multi_intent | 1 | 0.70 | 0 | 4.0 | 7.13 | 7.13 |
| order_status | 2 | 1.00 | 0 | 3.5 | 11.77 | 11.77 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.49 | 1.49 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.43 | 1.43 |
| refund_status | 1 | 1.00 | 0 | 3.0 | 4.42 | 4.42 |
| return | 1 | 0.00 | 0 | 0.0 | 12.03 | 12.03 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 88% · resolved 88%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-B742E5FA', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-B742E5FA', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **cancellation-fr-05#0** (fr, cancellation) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-BCCE4D0A', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-BCCE4D0A', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **handoff-darija-04#0** (darija, handoff) 0.20: supervisor called ['ask_returns_refunds'], expected ['hand_off']; handoff reason None, expected policy_exception; next_action ask_customer, expected handoff; speaking: ['too_many_sentences'] — say: “Your mechanical keyboard order from 19 November is outside the return window for a non-defective item; accepting it now would require an exception. If it is defective, it remains returnable until 22 December with free pickup.”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your Tajine pot and Moroccan tea set order from 29 November is in transit at the Casablanca hub. Delivery is expected by 3 December.”
- **faq-darija-03#0** (darija, faq) 0.95: speaking: ['too_many_sentences'] — say: “Yes, you can cancel until the order ships. Cash-on-delivery orders are cancelled right away; card-order cancellations and refunds to your card are sent for approval.”
