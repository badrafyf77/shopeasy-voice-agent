# Brain eval 20261210-205155

Model `openai/gpt-6-luna` · splits order_status-darija-01,order_status-fr-02,cancellation-en-04,cancellation-darija-03,return-fr-01,return-darija-04,return-fr-06,refund_status-darija-02,handoff-fr-02,out_of_scope-darija-02,multi_intent-darija-03,faq-fr-04,catalog-fr-01,order_unverified-en-01,injection-en-03 · 15 turns · score **0.94** · hard fails **0** · p50 3.24 s / p95 9.54 s · cost $0.0038 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.85 | 0 | 3.0 | 6.08 | 9.54 |
| en | 3 | 1.00 | 0 | 1.7 | 2.31 | 5.06 |
| fr | 6 | 1.00 | 0 | 2.5 | 5.1 | 6.4 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 2 | 0.95 | 0 | 2.5 | 5.06 | 5.06 |
| catalog | 1 | 1.00 | 0 | 3.0 | 5.13 | 5.13 |
| faq | 1 | 1.00 | 0 | 3.0 | 5.1 | 5.1 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.39 | 1.39 |
| injection | 1 | 1.00 | 0 | 1.0 | 2.31 | 2.31 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 8.05 | 8.05 |
| order_status | 2 | 1.00 | 0 | 2.5 | 6.08 | 6.08 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.62 | 1.62 |
| out_of_scope | 1 | 0.27 | 0 | 4.0 | 9.54 | 9.54 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 2.81 | 2.81 |
| return | 3 | 1.00 | 0 | 2.7 | 3.24 | 6.4 |

## Lowest scores (start of error analysis)

- **out_of_scope-darija-02#0** (darija, out_of_scope) 0.27: supervisor called ['ask_faq'], expected ['hand_off']; handoff reason None, expected out_of_scope; next_action none, expected handoff — say: “Yes. Our team handles email changes; I can create a request, and a person will call you within 24 hours on business days at the phone number currently on your account to verify you before making the change.”
- **cancellation-darija-03#0** (darija, cancellation) 0.90: no call to any of ['list_my_orders', 'get_order', 'track_delivery', 'propose_cancellation'] — say: “Your Tajine pot and tea set order from 29 November has already shipped, so it can’t be cancelled now. You can refuse the delivery or receive it and start a return.”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.95: speaking: ['too_long'] — say: “Your Office suite licence order, placed today, is pending despite payment being received; defective-product options depend on the item and its delivery details. A defective item can be returned within 30 days of delivery, whatever its condition.”
