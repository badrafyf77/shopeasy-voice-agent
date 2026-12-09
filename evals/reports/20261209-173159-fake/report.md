# Brain eval 20261209-173159-fake

Model `fake` · splits train,val,test · 8 turns · score **0.47** · hard fails **0** · p50 0.43 s / p95 0.72 s · cost $0.0000 · git 496a817

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 2 | 0.45 | 0 | 2.0 | 0.72 | 0.72 |
| en | 3 | 0.45 | 0 | 2.3 | 0.41 | 0.43 |
| fr | 3 | 0.50 | 0 | 3.0 | 0.71 | 0.71 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| faq | 8 | 0.47 | 0 | 2.5 | 0.43 | 0.72 |

## Lowest scores (start of error analysis)

- **docs-en-01#0** (en, faq) 0.34: supervisor called ['ask_returns_refunds'], expected ['ask_faq']; next_action ask_customer, expected none; missing fact (one of ['12-month', '12 months', 'twelve-month', 'twelve months']); no call to any of ['search_docs'] — say: “To look at your orders I first need to verify you: what is the phone number on your account?”
- **docs-darija-02#0** (darija, faq) 0.39: supervisor called ['ask_returns_refunds'], expected ['ask_faq']; next_action ask_customer, expected none; no call to any of ['search_docs'] — say: “To look at your orders I first need to verify you: what is the phone number on your account?”
- **docs-fr-01#0** (fr, faq) 0.50: missing fact (one of ['transport bolt', 'shipping bolt', 'bolts']); no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
- **docs-darija-01#0** (darija, faq) 0.50: missing fact (one of ['4 hours', 'four hours']); no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
- **docs-fr-02#0** (fr, faq) 0.50: missing fact (one of ['2 to 4 weeks', '2-4 weeks', 'two to four weeks', '2 and 4 weeks']); no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
- **docs-en-02#0** (en, faq) 0.50: missing fact (one of ['three attempts', '3 attempts', 'three times', '3 times', 'three delivery attempts', '3 delivery attempts']); no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
- **docs-en-03#0** (en, faq) 0.50: no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
- **docs-fr-03#0** (fr, faq) 0.50: no call to any of ['search_docs'] — say: “(fake brain) The shop answered: { "results": [ { "faq_id": "FAQ02", "question": "How much does delivery cost?", "answer": "Delivery is free on every order, anywhere in”
