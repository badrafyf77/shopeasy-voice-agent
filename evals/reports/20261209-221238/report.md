# Brain eval 20261209-221238

Model `openai/gpt-6-luna` · splits train,val,test · 8 turns · score **0.94** · hard fails **0** · p50 8.02 s / p95 12.6 s · cost $0.0373 · git a2e7d69

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 3 | 0.97 | 0 | 3.7 | 9.17 | 12.6 |
| en | 3 | 0.98 | 0 | 3.0 | 6.05 | 12.17 |
| fr | 2 | 0.83 | 0 | 2.0 | 7.7 | 7.7 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 7 | 0.93 | 0 | 3.1 | 8.02 | 12.6 |
| refund_status | 1 | 1.00 | 0 | 2.0 | 2.74 | 2.74 |

Judges on 7 specialist answers (see evals/reports/judge_agreement.md): grounded 100% · resolved 71%

## Lowest scores (start of error analysis)

- **help-fr-02#0** (fr, faq) 0.68: supervisor called ['for_someone_else'], expected ['ask_faq']; no call to any of ['search_faq', 'search_docs'] — say: “For privacy, only the account holder can ask about or change their orders, even with their permission: please ask them to call us themselves.”
- **help-darija-02#0** (darija, faq) 0.95: speaking: ['too_long'] — say: “ShopEasy does not offer direct exchanges; return the shoes and place a new order for the larger size, preferably ordering it first to help ensure it is in stock. Wrong-size shoes can be returned within 14 days of delivery if.”
- **help-en-02#0** (en, faq) 0.95: speaking: ['too_many_sentences'] — say: “No. ShopEasy never asks by phone for your card number, CVV, bank or one-time code, password, or a fee to release a refund.”
- **help-darija-03#0** (darija, faq) 0.95: speaking: ['too_long'] — say: “An item in the wrong colour counts as defective. You can return it for free within 30 days of delivery; if you want another colour, ShopEasy doesn’t do direct exchanges.”
- **help-en-01#0** (en, faq) 0.98:  — say: “If a ShopEasy gift card code doesn’t work, the team checks it and may send a replacement code or issue a refund. Once sent, codes generally can’t be returned or refunded unless they don’t work; any refund needs team approval.”
- **help-fr-01#0** (fr, faq) 0.98:  — say: “No. ShopEasy gift cards must be paid for by card; cash on delivery isn’t available for them.”
