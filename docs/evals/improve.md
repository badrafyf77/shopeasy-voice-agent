# Sara Improve

The [Analysis](analysis.md) and [Measure](measure.md) reports establish the targeted baseline. Each work package includes its own evidence and limitations.

| Part | Shipped in the workspace | Remaining evidence and defects |
|---|---|---|
| [1 · Voice and call UI](improve-part-1.md) | Matching greeting caption, microphone startup ordering, silent lookup progress | Gemini Live can still omit meaningful first-turn speech. Physical microphone and playback checks are pending. |
| [2 · Intent, consent and shop facts](improve-part-2.md) | Withdrawal and stale proposal guards, received-return grounding, callback evidence, refund quote and privacy handling | Combined callbacks can briefly relay stale spoken status. Delivered-order wording and exchange follow-through need more replay coverage. |
| [3 · Reliability and evaluation](improve-part-3.md) | Lookup supersession, fallback isolation, server timing, isolated session scoring and calibration preflight | Brevity and policy completeness still vary. Native listening review and independent ordinary-call samples remain open. |

The observed cases support targeted regression decisions. A representative service estimate needs newly sampled ordinary calls on one build with reviewed outcomes. Judge qualification requires a separate independently adjudicated set.

## Release status

The [golden regression run](../../evals/reports/deploy-20261215-030929/report.md) passed 37 of 40 cases. Release remains blocked. Three fresh callback runs passed after the timing fix. The email-change scenario needs a consent review, and follow-up questions after a ticket still sometimes bypass the shop lookup. The full replay panel and independent review are outstanding.
