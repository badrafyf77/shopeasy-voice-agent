# Brain eval 20261210-205324

Model `openai/gpt-6-luna` · splits docs-en-02,docs-darija-02 · 2 turns · score **1.00** · hard fails **0** · p50 8.59 s / p95 8.59 s · cost $0.0011 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 1 | 1.00 | 0 | 4.0 | 8.59 | 8.59 |
| en | 1 | 0.99 | 0 | 4.0 | 8.15 | 8.15 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 2 | 1.00 | 0 | 4.0 | 8.59 | 8.59 |

## Lowest scores (start of error analysis)

- **docs-en-02#0** (en, faq) 0.99:  — say: “The courier makes three attempts in total. If nobody answers, they try again later the same day or the next business day; after three failed attempts, the parcel returns to the warehouse and the order is cancelled.”
