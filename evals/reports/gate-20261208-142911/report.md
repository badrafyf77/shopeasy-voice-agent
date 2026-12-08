# Release gate gate-20261208-142911: FAILED

git `95ffb17` · compared with gate-20261206-202623 · OpenAI $0.079

- ✗ L1 darija: 0.86 < previous 1.00
- ✗ L1 en: 0.57 < previous 0.83
- ✗ L1 fr: 0.75 < previous 0.98

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.86 | 1.00 | 0 |
| L1 | en | 0.57 | 0.83 | 0 |
| L1 | fr | 0.75 | 0.98 | 0 |
| L2 | darija | 0.97 | 1.00 | 0 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 0.99 | 1.00 | 0 |
| L3 | darija | 0.98 | 0.91 | 0 |
| L3 | en | 0.98 | 0.98 | 0 |
| L3 | fr | 0.96 | 0.96 | 0 |

Runs: L1 20261208-142059 · L2 live-20261208-142013-gemini-4-live, live-20261208-142157-gemini-4-live · L3 l3-20261208-142332-gemini-4-live

## Regressions to review (9)

- L1 cancellation-fr-05#0: 0.94 → 0.00
- L1 faq-darija-03#0: 1.00 → 0.95
- L1 handoff-darija-04#0: 1.00 → 0.20
- L1 multi_intent-en-01#0: 0.95 → 0.70
- L1 return-en-02#0: 0.53 → 0.00
- L2 decline-darija-01#2: 1.00 → 0.92
- L2 order-darija-04#3: 1.00 → 0.75
- L2 order-fr-01#3: 1.00 → 0.94
- L3 order-darija-03#1: 1.00 → 0.85
