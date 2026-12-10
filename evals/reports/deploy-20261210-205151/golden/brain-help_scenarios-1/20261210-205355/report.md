# Brain eval 20261210-205355

Model `openai/gpt-6-luna` · splits help-fr-01,help-darija-01 · 2 turns · score **0.99** · hard fails **0** · p50 5.33 s / p95 5.33 s · cost $0.0003 · git 44a2da8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 1 | 1.00 | 0 | 3.0 | 4.86 | 4.86 |
| fr | 1 | 0.99 | 0 | 3.0 | 5.33 | 5.33 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 2 | 0.99 | 0 | 3.0 | 5.33 | 5.33 |

## Lowest scores (start of error analysis)

- **help-fr-01#0** (fr, faq) 0.99:  — say: “No. ShopEasy gift cards are digital codes and must be paid for by card; cash on delivery isn’t available for them.”
