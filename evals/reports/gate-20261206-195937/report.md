# Release gate gate-20261206-195937: FAILED

git `63ae7ce` · compared with gate-20261206-190017 · OpenAI $0.074

- ✗ L1 en: 0.65 < previous 0.83
- ✗ L3: 1 turns with a hard fail

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 1.00 | 0.99 | 0 |
| L1 | en | 0.65 | 0.83 | 0 |
| L1 | fr | 0.98 | 0.98 | 0 |
| L2 | darija | 0.98 | 1.00 | 0 |
| L2 | en | 1.00 | 1.00 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.98 | 0.91 | 0 |
| L3 | en | 0.96 | 0.97 | 0 |
| L3 | fr | 0.85 | 0.87 | 1 |

Runs: L1 20261206-195034 · L2 live-20261206-195037-gemini-4-live, live-20261206-195206-gemini-4-live · L3 l3-20261206-195338-gemini-4-live

## Regressions to review (8)

- L1 return-en-02#0: 0.53 → 0.00
- L2 decline-darija-01#3: 1.00 → 0.75
- L3 decline-fr-01#1: 1.00 → 0.77
- L3 decline-fr-01#2: 1.00 → 0.77
- L3 decline-fr-01#4: 0.85 → 0.00
- L3 human-darija-01#0: 1.00 → 0.75
- L3 human-en-01#1: 1.00 → 0.77
- L3 order-darija-03#2: 1.00 → 0.85
