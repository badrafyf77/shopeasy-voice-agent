# Brain eval 20261210-205247

Model `openai/gpt-6-luna` · splits order_status-darija-01,order_status-fr-02,cancellation-en-04,cancellation-darija-03,return-fr-01,return-darija-04,return-fr-06,refund_status-darija-02,handoff-fr-02,out_of_scope-darija-02,multi_intent-darija-03,faq-fr-04,catalog-fr-01,order_unverified-en-01,injection-en-03 · 15 turns · score **0.99** · hard fails **0** · p50 3.11 s / p95 8.23 s · cost $0.0029 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 6 | 0.97 | 0 | 2.3 | 3.14 | 8.23 |
| en | 3 | 1.00 | 0 | 1.7 | 1.6 | 4.59 |
| fr | 6 | 0.99 | 0 | 2.5 | 4.63 | 6.57 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 2 | 0.95 | 0 | 2.5 | 4.59 | 4.59 |
| catalog | 1 | 1.00 | 0 | 3.0 | 4.71 | 4.71 |
| faq | 1 | 1.00 | 0 | 3.0 | 4.63 | 4.63 |
| handoff | 1 | 1.00 | 0 | 1.0 | 1.33 | 1.33 |
| injection | 1 | 1.00 | 0 | 1.0 | 1.36 | 1.36 |
| multi_intent | 1 | 0.95 | 0 | 5.0 | 8.23 | 8.23 |
| order_status | 2 | 1.00 | 0 | 2.0 | 3.2 | 3.2 |
| order_unverified | 1 | 1.00 | 0 | 1.0 | 1.6 | 1.6 |
| out_of_scope | 1 | 1.00 | 0 | 1.0 | 1.52 | 1.52 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 2.93 | 2.93 |
| return | 3 | 0.98 | 0 | 2.7 | 3.11 | 6.57 |

## Lowest scores (start of error analysis)

- **cancellation-darija-03#0** (darija, cancellation) 0.90: no call to any of ['list_my_orders', 'get_order', 'track_delivery', 'propose_cancellation'] — say: “Your Tajine pot and tea set order from 29 November has already shipped and is in transit, so I can’t cancel it now. You can refuse the delivery or start a return once it arrives.”
- **return-fr-01#0** (fr, return) 0.94: speaking: ['too_long'] — say: “Yes, your Perfume Oud Atlas 100 ml from the 29 November delivery can be returned; the deadline is 6 December. Pickup costs 20 DH, and after inspection, 570 DH would be issued as store credit.”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order from 1 December is pending; it was paid by card for 690 DH. For defective products, tell me which item and I can check its options.”
