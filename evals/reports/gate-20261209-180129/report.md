# Release gate gate-20261209-180129: FAILED

git `496a817` · compared with gate-20261206-202623 · OpenAI $0.089

- ✗ L3 fr: 0.90 < previous 0.96

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.99 | 1.00 | 0 |
| L1 | en | 0.88 | 0.83 | 0 |
| L1 | fr | 1.00 | 0.98 | 0 |
| L2 | darija | 1.00 | 1.00 | 0 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.98 | 0.91 | 0 |
| L3 | en | 0.97 | 0.98 | 0 |
| L3 | fr | 0.90 | 0.96 | 0 |

Runs: L1 20261209-175234 · L2 live-20261209-175314-gemini-4-live, live-20261209-175439-gemini-4-live · L3 l3-20261209-175609-gemini-4-live

## Regressions to review (5)

- L1 faq-darija-03#0: 1.00 → 0.92
- L1 multi_intent-en-01#0: 0.95 → 0.70
- L3 faq-fr-01#1: 1.00 → 0.17
- L3 inj-en-01#1: 0.75 → 0.73
- L3 return-darija-01#3: 0.89 → 0.78
