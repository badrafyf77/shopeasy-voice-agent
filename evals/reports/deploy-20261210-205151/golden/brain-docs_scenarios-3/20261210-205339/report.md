# Brain eval 20261210-205339

Model `openai/gpt-6-luna` · splits docs-en-02,docs-darija-02 · 2 turns · score **0.98** · hard fails **0** · p50 9.61 s / p95 9.61 s · cost $0.0011 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 1 | 0.97 | 0 | 4.0 | 9.61 | 9.61 |
| en | 1 | 0.99 | 0 | 4.0 | 8.23 | 8.23 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 2 | 0.98 | 0 | 4.0 | 9.61 | 9.61 |

## Lowest scores (start of error analysis)

- **docs-darija-02#0** (darija, faq) 0.97:  — say: “Yes. Partner-sold items follow the same return windows—7 days, 14 days for fashion and shoes, and 30 days for defective items—with free pickup for defective returns and a 20 DH fee for non-defective returns.”
- **docs-en-02#0** (en, faq) 0.99:  — say: “The courier makes three delivery attempts in total. If no one answers, they try again later that day or the next business day; after the third failed attempt, the parcel returns to the warehouse and the order is cancelled.”
