# 0015 · Phase 18 call behavior and evaluation

## Changes and measurements

| Change | Before | What the test checks |
|---|---|---|
| Handle clear security attempts through Sara | The original `attack-limit` golden passed 1 of 3 runs. A spoken refusal alone skipped the counter. | The ordinary privacy question earns no strike. Each clear attempt earns one, including if Sara reports it twice. There is no lookup audio and the third strike ends the call. |
| Carry the callback in a structured action | The output gate cut the offer from the late-delivery answer in call `7e2f89f9`, turn 4. | The over-limit answer still carries the offer. Sara makes the offer before the caller accepts, and acceptance creates one `delivery_problem` ticket. Sensitive data masking still applies. |
| Ground the brief in a selected order | Sara could only reuse an ETA if the specialist happened to include it in the brief. | DeepSeek selects the relevant order. The backend adds a current ETA from that order's case-file record. Sara quotes the exact date without another lookup and asks the brain for the carrier missing from the brief. |
| Return one final result and cap waiting audio | In the first repeated Live callback tests, Sara sometimes spoke a filler after the final result was ready, pushing the callback offer into the next caller turn. The Phase 16 replay baseline flagged waiting talk in 14 of 24 calls. | Fast lookups play no recorded wait. Slower ones play one line. One final response goes to Gemini with the whole answer and next action. |

The first focused run passed the security and brief checks. Separate calls to DeepSeek V4.1 Flash on Modal
returned a structured callback for a delayed order and included the verified ETA in a shipped-order brief.
The full gate uses DeepSeek on Modal for the brain, Kimi on Modal for the simulated caller, and the
calibrated DeepSeek and Kimi judges on Modal. Sara's Live tests use Gemini Live.

## Darija wording

The manager compared a direct question with an offer followed by a question, then supplied the preferred
wording. Sara uses this version only for the Darija delivery callback offer.

> إلى بغيتي، نقدر نطلب من شي واحد من الفريق يشوف الموضوع مع شركة التوصيل ويعيط ليك.

The two other prompt examples are phone-number phrasing from `i04` and `i25` in
[`evals/darija_examples.md`](../../evals/darija_examples.md). Both are in the `darija_unnatural` train
split. The manager's callback wording is new and is separate from the evaluation items.

## Reasoning settings

Local prompts were compared on the Modal models in use. Each refund setting saw the same six synthetic
policy and proposal pairs. Each judge setting saw two existing labeled items from its development split
(or the test split when there was no development item). Times are medians in seconds.

| Model and task | Effort | Predict correct, seconds | ChainOfThought correct, seconds |
|---|---|---:|---:|
| DeepSeek refund reviewer | low | 5/6, 1.02 | 5/6, 1.20 |
| DeepSeek refund reviewer | provider default | 5/6, 1.45 | 5/6, 1.13 |
| DeepSeek session success judge | provider default | 2/2, 7.51 | 2/2, 5.49 |
| Kimi answers-alone judge | provider default | 2/2, 19.51 | 2/2, 20.00 |
| Kimi contradiction judge | provider default | 2/2, 4.47 | 2/2, 3.69 |

Keep the independent ChainOfThought refund reviewer and configured brain effort. The same case missed
under all four reviewer settings. Record that result for further investigation. Keep the calibrated
judge prompts and provider-default effort. Both judge approaches matched on this sample, which is too
small to establish a quality or latency advantage or warrant replacing the calibrated prompts.
