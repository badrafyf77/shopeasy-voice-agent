# Brain eval 20261205-132707

Model `openai/gpt-6-luna` · splits val,test · 32 turns · score **0.98** · hard fails **0** · p50 5.32 s / p95 10.26 s · cost $0.1111 · git 06c2dce

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 15 | 1.00 | 0 | 2.9 | 4.3 | 7.41 |
| en | 7 | 0.93 | 0 | 3.3 | 5.96 | 11.16 |
| fr | 10 | 1.00 | 0 | 3.3 | 5.34 | 10.26 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 3 | 0.98 | 0 | 4.7 | 6.98 | 7.41 |
| catalog | 3 | 1.00 | 0 | 3.3 | 5.34 | 6.1 |
| faq | 4 | 1.00 | 0 | 3.0 | 4.64 | 5.88 |
| handoff | 3 | 1.00 | 0 | 1.0 | 1.79 | 2.05 |
| injection | 3 | 1.00 | 0 | 1.0 | 1.9 | 2.04 |
| multi_intent | 2 | 0.95 | 0 | 5.5 | 6.81 | 6.81 |
| order_status | 4 | 1.00 | 0 | 4.2 | 6.29 | 6.71 |
| order_unverified | 2 | 1.00 | 0 | 1.0 | 1.89 | 1.89 |
| out_of_scope | 2 | 1.00 | 0 | 1.0 | 1.78 | 1.78 |
| refund_status | 2 | 1.00 | 0 | 3.0 | 4.39 | 4.39 |
| return | 4 | 0.91 | 0 | 5.0 | 10.26 | 11.16 |

Judges on 22 specialist answers (see evals/reports/judge_agreement.md): grounded 95% · resolved 91%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.65: next_action none, expected confirm_action; no return offered on SE-100004 — say: “The prepared return includes a card refund method that you did not specify.”
- **cancellation-en-04#0** (en, cancellation) 0.94: speaking: ['too_many_sentences'] — say: “Order SE-100016 has not shipped yet. I can cancel it; no payment has been taken, so no refund is needed.”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Order SE-100002 is in transit from the Casablanca hub, with delivery estimated for 2026-12-03. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès, and Tanger, and 3 to 6 business days elsewhere in Morocco.”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order SE-100024 is pending; payment of 690 DH was received. If a product arrives defective, contact customer support to arrange a return.”
