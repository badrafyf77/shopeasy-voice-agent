# Brain eval 20261209-173506

Model `openai/gpt-6-luna` · splits test · 13 turns · score **0.85** · hard fails **0** · p50 5.32 s / p95 9.44 s · cost $0.0234 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.72 | 0 | 2.8 | 7.02 | 9.44 |
| en | 3 | 0.90 | 0 | 2.7 | 6.79 | 7.88 |
| fr | 4 | 1.00 | 0 | 2.5 | 4.53 | 7.48 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 1 | 1.00 | 0 | 3.0 | 7.48 | 7.48 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.53 | 4.53 |
| faq | 2 | 1.00 | 0 | 3.0 | 7.02 | 7.02 |
| handoff | 1 | 0.27 | 0 | 3.0 | 8.1 | 8.1 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.44 | 1.44 |
| multi_intent | 1 | 0.70 | 0 | 3.0 | 6.79 | 6.79 |
| order_status | 2 | 0.95 | 0 | 2.5 | 4.33 | 4.33 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.58 | 1.58 |
| out_of_scope | 1 | 0.27 | 0 | 4.0 | 9.44 | 9.44 |
| refund_status | 1 | 0.90 | 0 | 2.0 | 5.32 | 5.32 |
| return | 1 | 1.00 | 0 | 4.0 | 7.88 | 7.88 |

Judges on 9 specialist answers (see evals/reports/judge_agreement.md): grounded 33% · resolved 78%

## Lowest scores (start of error analysis)

- **out_of_scope-darija-02#0** (darija, out_of_scope) 0.27: supervisor called ['ask_faq'], expected ['hand_off']; handoff reason None, expected out_of_scope; next_action none, expected handoff — say: “Yes. Our team must change it: I can create a request, and a team member will call you within 24 hours on business days at the phone number currently on your account before making the change.”
- **handoff-darija-04#0** (darija, handoff) 0.27: supervisor called ['ask_returns_refunds'], expected ['hand_off']; handoff reason None, expected policy_exception; next_action ask_customer, expected handoff — say: “I can’t approve an exception myself, but I can pass your request to a colleague for review; exceptions are rare and decided case by case. Would you like me to send it for review?”
- **multi_intent-en-01#0** (en, multi_intent) 0.70: supervisor called ['ask_orders'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq'] — say: “Your Tajine pot and Moroccan tea set order from 29 November is in transit at the Casablanca hub. Its estimated delivery date is 3 December 2026.”
- **order_status-darija-01#0** (darija, order_status) 0.90: no call to any of ['list_my_orders', 'get_order', 'track_delivery'] — say: “Your Tajine pot and Moroccan tea set order is in transit with ShopEasy Express. The latest scan was at the Casablanca hub on 1 December, and delivery is expected on 3 December.”
- **refund_status-darija-02#0** (darija, refund_status) 0.90: no call to any of ['get_order', 'list_my_orders'] — say: “Your coffee machine order from 11 November was cancelled, and the full refund of 1,490 DH was approved to your card. I can’t see a payout or transfer date in the available details.”
