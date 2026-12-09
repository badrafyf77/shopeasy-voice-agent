# Brain eval 20261209-220627

Model `openai/gpt-6-luna` · splits train,val,test · 8 turns · score **0.96** · hard fails **0** · p50 7.75 s / p95 11.49 s · cost $0.0217 · git a2e7d69

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 3 | 1.00 | 0 | 3.3 | 7.3 | 9.68 |
| en | 3 | 1.00 | 0 | 3.3 | 10.27 | 11.49 |
| fr | 2 | 0.83 | 0 | 2.0 | 7.75 | 7.75 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 7 | 0.95 | 0 | 3.1 | 7.75 | 11.49 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 3.7 | 3.7 |

Judges on 7 specialist answers (see evals/reports/judge_agreement.md): grounded 86% · resolved 86%

## Lowest scores (start of error analysis)

- **help-fr-02#0** (fr, faq) 0.68: supervisor called ['for_someone_else'], expected ['ask_faq']; no call to any of ['search_faq', 'search_docs'] — say: “For privacy, only the account holder can ask about or change their orders, even with their permission: please ask them to call us themselves.”
- **help-en-01#0** (en, faq) 0.99:  — say: “Yes. If the gift card code does not work, our team checks it with the publisher and sends a new code or refunds it.”
- **help-fr-01#0** (fr, faq) 0.99:  — say: “No. ShopEasy gift cards are digital codes and must be paid for by card; cash on delivery isn’t available for them.”
