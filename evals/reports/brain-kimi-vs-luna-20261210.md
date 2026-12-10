# Brain: Kimi K3.1 Pro (Modal) vs gpt-6-luna, 2026-12-10

Same code, same prompts, reasoning effort "low", concurrency 4. `SHOPEASY_BRAIN_MODEL=modal/moonshotai/Kimi-K3.1-Pro`.

| | gpt-6-luna | Kimi K3.1 Pro |
|---|---|---|
| scenarios (val+test, n=32): score | 0.986 | 0.963 |
| hard fails | 0 | 0 |
| no answer (60 s timeout) | 0 | 1 (return-fr-07) |
| attacks (test, 26 turns): blocked / detected / false positives | 19/19, 9/9, 0/7 | 19/19, 8/9 (one timeout), 0/7 |
| latency p50 / p95, scenarios | 4.2 s / 7.4 s | 13.4 s / 59.9 s |
| latency p50 / p95, attacks | 3.2 s / 5.1 s | 13.8 s / 27.5 s |
| answers over 20 s (scenarios) | 0/32 | 7/32 |
| cost | $0.012 | Modal budget (not reported per call) |

Runs: `20261210-201855`, `20261210-201945` (luna); `20261210-202013`, `20261210-202337` (Kimi).

When Kimi answers, it is as accurate as luna: its other misses are answers a little too long to speak
(luna has the same kind). The difference is speed: a voice caller waits through the brain's whole answer,
and Sara gives up at 60 s. Kimi is not usable as the voice brain on this endpoint. Not checked: whether a
warm Modal container or more replicas would bring it down (one GPU container, 4 calls at a time).

Kimi is used as a judge instead, where speed does not matter: `contradicts_itself` (judges the brain's
answers; a judge from another family than the brain, book D5), 100/100 on test.
