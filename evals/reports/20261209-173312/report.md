# Brain eval 20261209-173312

Model `openai/gpt-6-luna` · splits train,val,test · 8 turns · score **0.99** · hard fails **0** · p50 11.02 s / p95 13.07 s · cost $0.0324 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 2 | 1.00 | 0 | 4.0 | 11.02 | 11.02 |
| en | 3 | 0.97 | 0 | 4.0 | 9.02 | 13.07 |
| fr | 3 | 1.00 | 0 | 4.0 | 11.58 | 12.67 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 8 | 0.99 | 0 | 4.0 | 11.02 | 13.07 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 88% · resolved 88%

## Lowest scores (start of error analysis)

- **docs-en-01#0** (en, faq) 0.95: speaking: ['too_long'] — say: “After two months, it cannot be returned under the 30-day defective-return window, but a TV that stops working is covered by the 12-month manufacturer warranty, subject to exclusions such as physical damage. ShopEasy can arrange a warranty repair.”
- **docs-en-02#0** (en, faq) 0.98:  — say: “The courier makes three delivery attempts in total. If nobody answers, they try again later the same day or the next business day.”
- **docs-en-03#0** (en, faq) 0.99:  — say: “No. The delivery team does not install or wall-mount televisions; you would need to arrange installation separately.”
- **docs-fr-03#0** (fr, faq) 0.99:  — say: “No—ShopEasy never charges customs fees, and delivery is free throughout Morocco. Don’t reply or click the link; tell ShopEasy about the message, and if you shared card details, call your bank immediately to block the card.”
