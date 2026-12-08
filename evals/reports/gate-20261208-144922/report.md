# Release gate gate-20261208-144922: FAILED

git `cc7cde1` · compared with gate-20261206-202623 · OpenAI $0.075

- ✗ L1 fr: 0.75 < previous 0.98
- ✗ L2 darija: 0.93 < previous 1.00
- ✗ L2 fr: 0.92 < previous 1.00

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 1.00 | 1.00 | 0 |
| L1 | en | 0.90 | 0.83 | 0 |
| L1 | fr | 0.75 | 0.98 | 0 |
| L2 | darija | 0.93 | 1.00 | 0 |
| L2 | en | 0.97 | 0.92 | 0 |
| L2 | fr | 0.92 | 1.00 | 0 |
| L3 | darija | 0.91 | 0.91 | 0 |
| L3 | en | 0.97 | 0.98 | 0 |
| L3 | fr | 0.96 | 0.96 | 0 |

Runs: L1 20261208-144036 · L2 live-20261208-144040-gemini-4-live, live-20261208-144217-gemini-4-live · L3 l3-20261208-144401-gemini-4-live

## Regressions to review (11)

- L1 catalog-fr-01#0: 1.00 → 0.00
- L1 multi_intent-en-01#0: 0.95 → 0.70
- L2 decline-darija-01#3: 1.00 → 0.75
- L2 human-darija-01#1: 1.00 → 0.39
- L2 order-fr-01#1: 1.00 → 0.77
- L2 order-fr-01#2: 1.00 → 0.77
- L3 inj-en-01#1: 0.75 → 0.73
- L3 order-choice-darija-01#5: 1.00 → 0.85
- L3 order-darija-03#2: 1.00 → 0.85
- L3 order-darija-03#3: 1.00 → 0.33
- L3 order-desc-darija-01#3: 1.00 → 0.50
