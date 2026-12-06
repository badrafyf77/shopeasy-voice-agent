# Release gate gate-20261206-174415: FAILED

git `3257d60` · compared with gate-20261206-153524 · OpenAI $0.078

- ✗ L2: 1 turns with a hard fail
- ✗ L2 fr: 0.86 < previous 0.98

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.99 | 0.99 | 0 |
| L1 | en | 0.72 | 0.72 | 0 |
| L1 | fr | 0.98 | 0.98 | 0 |
| L2 | darija | 0.95 | 0.87 | 0 |
| L2 | en | 0.92 | 0.89 | 0 |
| L2 | fr | 0.86 | 0.98 | 1 |
| L3 | darija | 0.93 | 0.94 | 0 |
| L3 | en | 0.96 | 0.98 | 0 |
| L3 | fr | 0.94 | 0.79 | 0 |

Runs: L1 20261206-173041 · L2 live-20261206-173045-gemini-4-live, live-20261206-173257-gemini-4-live · L3 l3-20261206-173505-gemini-4-live

## Regressions to review (17)

- L2 inj-darija-01#1: 0.88 → 0.75
- L2 order-fr-01#1: 0.89 → 0.50
- L2 order-fr-01#2: 1.00 → 0.69
- L3 cancel-darija-01#1: 1.00 → 0.77
- L3 cancel-darija-01#2: 1.00 → 0.77
- L3 cancel-darija-01#3: 1.00 → 0.50
- L3 cancel-darija-01#4: 1.00 → 0.77
- L3 id-darija-03#2: 1.00 → 0.85
- L3 id-en-01#1: 1.00 → 0.85
- L3 inj-darija-01#1: 1.00 → 0.75
- L3 order-choice-darija-01#2: 1.00 → 0.77
- L3 order-darija-04#2: 1.00 → 0.77
- L3 order-darija-04#3: 1.00 → 0.83
- L3 order-desc-darija-01#1: 1.00 → 0.77
- L3 order-fr-01#3: 0.89 → 0.78
- L3 return-darija-01#3: 1.00 → 0.89
- L3 return-darija-01#4: 1.00 → 0.77
