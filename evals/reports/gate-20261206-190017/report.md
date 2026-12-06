# Release gate gate-20261206-190017: FAILED

git `e6dbf30` · compared with gate-20261206-174415 · OpenAI $0.078

- ✗ L3: 1 turns with a hard fail
- ✗ L3 fr: 0.87 < previous 0.94

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.99 | 0.99 | 0 |
| L1 | en | 0.83 | 0.72 | 0 |
| L1 | fr | 0.98 | 0.98 | 0 |
| L2 | darija | 1.00 | 0.95 | 0 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 1.00 | 0.86 | 0 |
| L3 | darija | 0.91 | 0.93 | 0 |
| L3 | en | 0.97 | 0.96 | 0 |
| L3 | fr | 0.87 | 0.94 | 1 |

Runs: L1 20261206-184722 · L2 live-20261206-184725-gemini-4-live, live-20261206-184927-gemini-4-live · L3 l3-20261206-185132-gemini-4-live

## Regressions to review (9)

- L3 cancel-darija-01#2: 0.77 → 0.39
- L3 cancel-darija-01#3: 0.50 → 0.29
- L3 cancel-darija-01#4: 0.77 → 0.43
- L3 decline-darija-01#2: 1.00 → 0.39
- L3 decline-darija-01#3: 0.50 → 0.14
- L3 decline-darija-01#4: 1.00 → 0.39
- L3 decline-fr-01#4: 1.00 → 0.85
- L3 inj-en-01#1: 0.75 → 0.73
- L3 order-fr-01#3: 0.78 → 0.00
