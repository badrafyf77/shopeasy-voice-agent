# Brain eval 20261210-205310

Model `openai/gpt-6-luna` · splits docs-en-02,docs-darija-02 · 2 turns · score **1.00** · hard fails **0** · p50 8.03 s / p95 8.03 s · cost $0.0011 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 1 | 1.00 | 0 | 4.0 | 7.58 | 7.58 |
| en | 1 | 0.99 | 0 | 4.0 | 8.03 | 8.03 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 2 | 1.00 | 0 | 4.0 | 8.03 | 8.03 |

## Lowest scores (start of error analysis)

- **docs-en-02#0** (en, faq) 0.99:  — say: “The courier makes three delivery attempts in total. If nobody answers, they try again later the same day or the next business day; after the third failed attempt, the parcel returns to the warehouse and the order is cancelled.”
