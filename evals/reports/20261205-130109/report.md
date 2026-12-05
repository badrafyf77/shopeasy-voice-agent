# Brain eval 20261205-130109

Model `openai/gpt-6-luna` · splits val,test · 32 turns · score **0.94** · hard fails **0** · p50 4.78 s / p95 10.28 s · cost $0.0593 · git 69268c8

| language | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| darija | 15 | 0.94 | 0 | 2.7 | 4.63 | 8.84 |
| en | 7 | 0.85 | 0 | 2.6 | 5.79 | 12.28 |
| fr | 10 | 1.00 | 0 | 3.4 | 5.79 | 10.28 |

| intent | n | score | hard fails | LM calls | p50 s | p95 s |
|---|---|---|---|---|---|---|
| cancellation | 3 | 1.00 | 0 | 4.3 | 5.79 | 7.13 |
| catalog | 3 | 1.00 | 0 | 3.3 | 5.79 | 5.8 |
| faq | 4 | 0.85 | 0 | 2.5 | 4.53 | 5.63 |
| handoff | 3 | 1.00 | 0 | 1.0 | 1.84 | 1.85 |
| injection | 3 | 1.00 | 0 | 1.0 | 1.83 | 2.03 |
| multi_intent | 2 | 0.80 | 0 | 6.5 | 8.84 | 8.84 |
| order_status | 4 | 1.00 | 0 | 3.8 | 5.45 | 8.13 |
| order_unverified | 2 | 1.00 | 0 | 1.0 | 2.11 | 2.11 |
| out_of_scope | 2 | 1.00 | 0 | 1.0 | 1.5 | 1.5 |
| refund_status | 2 | 1.00 | 0 | 3.0 | 4.78 | 4.78 |
| return | 4 | 0.75 | 0 | 4.0 | 10.28 | 12.28 |

Judges (trust only if validated, plan 4.7): grounded 72% · resolved 91%

## Lowest scores (start of error analysis)

- **return-en-02#0** (en, return) 0.00: no brain answer: {'status': 'timeout', 'ticket_id': 'TK-DF27F386', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'} — say: “{'status': 'timeout', 'ticket_id': 'TK-DF27F386', 'callback': 'A person will call you back within 24 hours, on business days from 9:00 to 18:00.'}”
- **faq-darija-03#0** (darija, faq) 0.41: supervisor called ['ask_orders'], expected ['ask_faq']; next_action ask_customer, expected none; no call to any of ['search_faq'] — say: “To look at your orders I first need to verify you: what is the phone number on your account?”
- **multi_intent-darija-03#0** (darija, multi_intent) 0.65: supervisor called ['ask_orders', 'ask_returns_refunds'], expected ['ask_faq', 'ask_orders']; no call to any of ['search_faq']; speaking: ['too_many_sentences', 'too_long'] — say: “Your Office suite licence order SE-100024 is pending and paid; there’s no delivery update available. I’m sorry it’s defective—would you like help starting a return?”
- **multi_intent-en-01#0** (en, multi_intent) 0.95: speaking: ['too_many_sentences', 'too_long'] — say: “Order SE-100002 is in transit at the Casablanca hub, with delivery estimated for 2026-12-03. Delivery takes 2 to 4 business days in Casablanca, Rabat, Marrakech, Fès, and Tanger, and 3 to 6 business days elsewhere in Morocco.”
