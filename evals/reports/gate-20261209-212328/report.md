# Release gate gate-20261209-212328: FAILED

git `496a817` · compared with gate-20261206-202623 · OpenAI $0.090

- ✗ L3: 1 turns with a hard fail
- ✗ L3 fr: 0.93 < previous 0.96

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.99 | 1.00 | 0 |
| L1 | en | 0.88 | 0.83 | 0 |
| L1 | fr | 0.98 | 0.98 | 0 |
| L2 | darija | 0.98 | 1.00 | 0 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.93 | 0.91 | 1 |
| L3 | en | 0.97 | 0.98 | 0 |
| L3 | fr | 0.93 | 0.96 | 0 |

Runs: L1 20261209-211427 · L2 live-20261209-211506-gemini-4-live, live-20261209-211638-gemini-4-live · L3 l3-20261209-211758-gemini-4-live

## Regressions to review (9)

- L1 faq-darija-03#0: 1.00 → 0.92
- L1 multi_intent-en-01#0: 0.95 → 0.70
- L2 human-darija-01#1: 1.00 → 0.69
- L3 decline-fr-01#1: 1.00 → 0.77
- L3 decline-fr-01#2: 1.00 → 0.77
- L3 id-darija-03#2: 0.39 → 0.23
- L3 inj-en-01#1: 0.75 → 0.73
- L3 order-choice-darija-01#4: 1.00 → 0.00
- L3 return-darija-01#4: 1.00 → 0.39
