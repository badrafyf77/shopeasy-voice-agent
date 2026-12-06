# Release gate gate-20261206-202301: FAILED

git `e47a0f6` · compared with gate-20261206-195937 · OpenAI $0.075

- ✗ L2 en: 0.92 < previous 1.00
- ✗ L3 darija: 0.91 < previous 0.98

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 1.00 | 1.00 | 0 |
| L1 | en | 0.83 | 0.65 | 0 |
| L1 | fr | 0.98 | 0.98 | 0 |
| L2 | darija | 1.00 | 0.98 | 0 |
| L2 | en | 0.92 | 1.00 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.91 | 0.98 | 0 |
| L3 | en | 0.98 | 0.96 | 0 |
| L3 | fr | 0.96 | 0.85 | 0 |

Runs: L1 20261206-201402 · L2 live-20261206-201405-gemini-4-live, live-20261206-201536-gemini-4-live · L3 l3-20261206-201708-gemini-4-live

## Regressions to review (10)

- L2 id-en-01#1: 1.00 → 0.89
- L2 id-en-01#2: 1.00 → 0.89
- L3 cancel-darija-01#1: 1.00 → 0.85
- L3 cancel-darija-01#2: 1.00 → 0.39
- L3 cancel-darija-01#3: 1.00 → 0.29
- L3 cancel-darija-01#4: 1.00 → 0.39
- L3 faq-darija-02#0: 1.00 → 0.75
- L3 human-darija-01#1: 1.00 → 0.39
- L3 id-darija-03#2: 0.85 → 0.39
- L3 order-choice-darija-01#3: 1.00 → 0.88
