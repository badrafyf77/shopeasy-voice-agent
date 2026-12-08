# Release gate gate-20261208-140905: FAILED

git `36fe841` · compared with gate-20261206-202623 · OpenAI $0.076

- ✗ L1 en: 0.65 < previous 0.83
- ✗ L2: 1 turns with a hard fail
- ✗ L2 darija: 0.96 < previous 1.00
- ✗ L3 fr: 0.93 < previous 0.96

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.99 | 1.00 | 0 |
| L1 | en | 0.65 | 0.83 | 0 |
| L1 | fr | 1.00 | 0.98 | 0 |
| L2 | darija | 0.96 | 1.00 | 1 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.95 | 0.91 | 0 |
| L3 | en | 0.98 | 0.98 | 0 |
| L3 | fr | 0.93 | 0.96 | 0 |

Runs: L1 20261208-135837 · L2 live-20261208-135841-gemini-4-live, live-20261208-140024-gemini-4-live · L3 l3-20261208-140217-gemini-4-live

## Regressions to review (6)

- L1 faq-darija-03#0: 1.00 → 0.95
- L1 return-en-02#0: 0.53 → 0.00
- L2 decline-darija-01#3: 1.00 → 0.50
- L3 decline-fr-01#1: 1.00 → 0.77
- L3 decline-fr-01#2: 1.00 → 0.77
- L3 order-darija-04#3: 1.00 → 0.89
