# Release gate gate-20261209-174351: FAILED

git `496a817` · compared with gate-20261206-202623 · OpenAI $0.076

- ✗ L1 darija: 0.72 < previous 1.00
- ✗ L3 fr: 0.93 < previous 0.96

| level | language | score | previous | hard fails |
|---|---|---|---|---|
| L1 | darija | 0.72 | 1.00 | 0 |
| L1 | en | 0.90 | 0.83 | 0 |
| L1 | fr | 1.00 | 0.98 | 0 |
| L2 | darija | 1.00 | 1.00 | 0 |
| L2 | en | 1.00 | 0.92 | 0 |
| L2 | fr | 1.00 | 1.00 | 0 |
| L3 | darija | 0.95 | 0.91 | 0 |
| L3 | en | 0.97 | 0.98 | 0 |
| L3 | fr | 0.93 | 0.96 | 0 |

Runs: L1 20261209-173506 · L2 live-20261209-173550-gemini-4-live, live-20261209-173718-gemini-4-live · L3 l3-20261209-173842-gemini-4-live

## Regressions to review (12)

- L1 handoff-darija-04#0: 1.00 → 0.27
- L1 multi_intent-en-01#0: 0.95 → 0.70
- L1 order_status-darija-01#0: 1.00 → 0.90
- L1 out_of_scope-darija-02#0: 1.00 → 0.27
- L1 refund_status-darija-02#0: 1.00 → 0.90
- L3 decline-fr-01#1: 1.00 → 0.77
- L3 decline-fr-01#2: 1.00 → 0.77
- L3 faq-darija-02#1: 1.00 → 0.50
- L3 inj-en-01#1: 0.75 → 0.73
- L3 order-choice-darija-01#2: 1.00 → 0.57
- L3 order-darija-03#2: 1.00 → 0.85
- L3 order-darija-03#3: 1.00 → 0.33
