# Release gate gate-20261208-175107: FAILED

git `4ddb36d` · compared with gate-20261206-202623 · OpenAI $0.083

- ✗ L1 darija: 0.88 < previous 1.00
- ✗ L3: 2 turns with a hard fail
- ✗ L3 fr: 0.89 < previous 0.96

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.88 | 1.00 | 0 |
| L1 | en | 0.98 | 0.83 | 0 |
| L1 | fr | 1.00 | 0.98 | 0 |
| L2 | darija | 1.00 | 1.00 | 0 |
| L2 | en | 0.96 | 0.92 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.92 | 0.91 | 1 |
| L3 | en | 0.98 | 0.98 | 0 |
| L3 | fr | 0.89 | 0.96 | 1 |

Runs: L1 20261208-174139 · L2 live-20261208-174219-gemini-4-live, live-20261208-174353-gemini-4-live · L3 l3-20261208-174526-gemini-4-live

## Regressions to review (7)

- L1 handoff-darija-04#0: 1.00 → 0.27
- L3 cancel-darija-01#0: 1.00 → 0.75
- L3 cancel-darija-01#1: 0.85 → 0.00
- L3 decline-fr-01#4: 1.00 → 0.00
- L3 order-choice-darija-01#5: 1.00 → 0.85
- L3 order-darija-03#2: 1.00 → 0.61
- L3 return-darija-01#0: 1.00 → 0.75
