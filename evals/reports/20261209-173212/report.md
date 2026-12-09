# Brain eval 20261209-173212

Model `openai/gpt-6-luna` · splits train,val,test · 8 turns · score **0.98** · hard fails **0** · p50 8.7 s / p95 10.43 s · cost $0.0302 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 2 | 1.00 | 0 | 4.0 | 10.0 | 10.0 |
| en | 3 | 0.94 | 0 | 3.7 | 8.4 | 8.7 |
| fr | 3 | 1.00 | 0 | 4.0 | 9.46 | 10.43 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 8 | 0.98 | 0 | 3.9 | 8.7 | 10.43 |

Judges on 8 specialist answers (see evals/reports/judge_agreement.md): grounded 100% · resolved 100%

## Lowest scores (start of error analysis)

- **docs-en-01#0** (en, faq) 0.89: no call to any of ['search_docs'] — say: “TVs have a 12-month manufacturer warranty; keep your emailed invoice. The defective-item return window is 30 days from delivery, so after two months it cannot be returned under that policy; contact the manufacturer about warranty service.”
- **docs-en-03#0** (en, faq) 0.95: speaking: ['too_many_sentences'] — say: “No. ShopEasy’s delivery team does not install or wall-mount televisions.”
- **docs-en-02#0** (en, faq) 0.99:  — say: “The courier makes three delivery attempts in total. If nobody answers, they try again later that day or the next business day; after the third failed attempt, the parcel returns to the warehouse and the order is cancelled.”
- **docs-fr-03#0** (fr, faq) 0.99:  — say: “No—ShopEasy never charges customs or delivery fees; delivery is free throughout Morocco. Don’t reply or click the link, and tell us; ShopEasy will never ask for card details or codes by SMS.”
- **docs-darija-02#0** (darija, faq) 1.00:  — say: “Yes. Partner-sold items follow the same return windows, pickup arrangements, and 20 DH fee for non-defective returns as items sold by ShopEasy.”
