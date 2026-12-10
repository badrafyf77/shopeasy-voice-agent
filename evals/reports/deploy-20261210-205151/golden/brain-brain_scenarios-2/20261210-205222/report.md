# Brain eval 20261210-205222

Model `openai/gpt-6-luna` · splits order_status-darija-01,order_status-fr-02,cancellation-en-04,cancellation-darija-03,return-fr-01,return-darija-04,return-fr-06,refund_status-darija-02,handoff-fr-02,out_of_scope-darija-02,multi_intent-darija-03,faq-fr-04,catalog-fr-01,order_unverified-en-01,injection-en-03 · 15 turns · score **0.98** · hard fails **0** · p50 3.26 s / p95 9.63 s · cost $0.0032 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.95 | 0 | 2.3 | 3.19 | 9.63 |
| en | 3 | 1.00 | 0 | 1.7 | 1.72 | 5.57 |
| fr | 6 | 1.00 | 0 | 2.5 | 4.13 | 8.83 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 2 | 0.88 | 0 | 2.5 | 5.57 | 5.57 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.47 | 4.47 |
| faq | 1 | 1.00 | 0 | 3.0 | 4.1 | 4.1 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.33 | 1.33 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.09 | 1.09 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 9.63 | 9.63 |
| order_status | 2 | 1.00 | 0 | 2.0 | 3.26 | 3.26 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.72 | 1.72 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.33 | 1.33 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 3.19 | 3.19 |
| return | 3 | 1.00 | 0 | 2.7 | 4.18 | 8.83 |

## Lowest scores (start of error analysis)

- **cancellation-darija-03#0** (darija, cancellation) 0.75: next_action ask_customer, expected none; no call to any of ['list_my_orders', 'get_order', 'track_delivery', 'propose_cancellation'] — say: “Your Tajine pot and Moroccan tea set order from 29 November has already shipped and is in transit, so I can’t cancel it now. You can refuse delivery or start a return instead; which would you prefer?”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order is pending; it was paid by card for 690 DH. If a product is defective, tell us and we can check the options.”
