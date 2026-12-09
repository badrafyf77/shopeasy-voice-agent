# Brain eval 20261209-221314

Model `openai/gpt-6-luna` · splits train,val,test · 8 turns · score **0.99** · hard fails **0** · p50 8.82 s / p95 9.47 s · cost $0.0765 · git a2e7d69

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 2 | 1.00 | 0 | 4.0 | 8.82 | 8.82 |
| en | 3 | 0.98 | 0 | 4.0 | 7.94 | 9.47 |
| fr | 3 | 1.00 | 0 | 4.0 | 8.91 | 9.21 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 8 | 0.99 | 0 | 4.0 | 8.82 | 9.47 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 100% · resolved 100%

## Lowest scores (start of error analysis)

- **docs-en-01#0** (en, faq) 0.95: speaking: ['too_long'] — say: “After two months, it cannot be returned under the 30-day defective-return window, but a TV is covered by a 12-month manufacturer warranty for eligible faults. ShopEasy can arrange a warranty repair; if the brand says it cannot be repaired.”
- **docs-fr-01#0** (fr, faq) 1.00:  — say: “Before the first use, remove the transport bolts from the back; running it with them in place can damage the drum. Our guide doesn’t specify leveling or an empty cycle, so I’m not sure about those.”
- **docs-en-02#0** (en, faq) 1.00:  — say: “The courier makes three delivery attempts in total. They may try again later the same day or the next business day, and after the third failed attempt the parcel returns to the warehouse and the order is cancelled.”
- **docs-en-03#0** (en, faq) 1.00:  — say: “No. The delivery team does not install or wall-mount televisions; the wall bracket is usually sold separately.”
