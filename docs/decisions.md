# Decisions

Why the system is built the way it is. Code comments cite these numbers ("decision 0003"). The design itself is in
[ARCHITECTURE.md](ARCHITECTURE.md). The original records, with every measurement, are in the git history at `ab46b0f`.

## 0001 · LangGraph inside one DSPy module

LangGraph holds the state and the parallel steps, DSPy makes every LLM call, and one `dspy.Module` (`ShopBrain`) wraps
both, so the whole brain can be evaluated or optimized as one program. Rules that follow from tests:

- Build the graph for each call (about 1 ms). Optimizers copy the module, and a copied compiled graph breaks.
- Never name a module attribute `_compiled`: DSPy uses it.
- `aforward` is the real implementation; `forward` only wraps it for synchronous callers.

## 0002 · Native tool calling

The supervisor and specialists use the provider's native tool calls, through `ChatAdapter`.

- **Guardrail outputs are tools** (`hand_off`, `report_injection`). A model that replies with tool calls usually
  writes no text, so ordinary output fields come back empty.
- **The brain refuses to start if its model does not declare tool support.** DSPy would otherwise switch to
  text-mode tool calls without an error.
- The wire test relies on internal DSPy paths, so a DSPy upgrade may break it.

## 0003 · Identity and write access

The caller gives a phone number, Sara reads back the first name, and the caller confirms. Three failures open a ticket.
An action needs the verified caller's yes, and code then mints a one-off write token for that order. Specialists only
hold read tokens, so they can propose but never execute.

**Accepted risk, for fake data only:** someone who knows a customer's phone number can pass as that customer. An order
number is no second factor, because Sara sees order numbers in the brain's answers. Add a real one, such as an OTP,
before any real deployment.

## 0004 · Gemini Live on ADK

ADK runs the Live session and reconnects by itself when Google closes it. Findings that shape the code:

- Live works on API `v1beta`. The `google-genai` client defaults to `v1`, which returns 404 for these models.
- ADK events do not carry the real `ask_brain` results. The page and the evals read them from the code layer.
- A tool call can arrive before the transcript of the caller's answer. A confirmation therefore needs a caller turn
  after the question, and code waits up to 2 s for it.
- If the brain hands off, code creates the ticket, so it never depends on Sara making one more call.

## 0005 · Live model: `gemini-4-live`, fallback `gemini-3.8-live`

Compared on 27 typed scenarios, 2026-12-05:

| Model | Score | Darija | Turns with a hard failure | Turns timed out |
|---|---:|---:|---:|---:|
| `gemini-4-live` | 0.94 | 0.93 | 0 | 0 |
| `gemini-3.8-live` | 0.86 | 0.82 | 1 | 1 |
| `gemini-2.5-flash-native-audio` | 0.54 | 0.50 | 0 | 33 |

The turns were typed, so the ranking may differ on speech.

## 0006 · Orders by description

Callers rarely know an order number, and speech recognition loses digits in codes like SE-100008. Callers describe the
order, the brain matches it, and orders are spoken as product and date. Sara says a number only if the caller did.

## 0007 · Low reasoning effort for the brain

On 30 scenarios, `low` scored 0.986 with a median of 4.3 s. The default effort scored 0.931 and 0.958 in two runs, with
medians of 5.4 s and 4.7 s. The slowest answers did not improve: they come from the number of calls in a row.

## 0008 · The shop runs on the real date

With a frozen demo date, a late order still looked on time. The MCP servers now shift every seeded date at startup so
that today is today. Evals use copies moved back to the seed date, 2026-12-01, because their expected answers hold that
date's facts. Lateness is computed in code. A call that crosses midnight keeps the earlier date.

## 0009 · One trace per call, and recorded audio

The JSONL call log is the trace. Real calls, scripts and simulations all write the same format, so one set of
evaluators reads them all. MLflow also stored the raw prompts, but it was a second copy to run and purge, so it was
removed on 2026-12-23. Real calls are also saved as stereo audio, because some bugs cannot
be settled without hearing the call. Logs and audio are deleted after 30 days, except calls that carry a review label.
The page asks "Was your problem solved?" after hang-up, so Sara does not have to. Few callers answer, so the manager
page relies on the after-call review instead (decision 0014).

The call files keep phone numbers as they were said since 2026-12-26, because the manager and the judges could not follow
a call without them. **Accepted for fake customers only:** mask them again before real ones call.

## 0010 · The brain checks the yes

In two test calls the caller answered "which order?" with "the djellaba one", and Sara took it as a yes and cancelled.
Now a separate brain step reads the caller's words before any action. Only a clear yes runs it; a no, an error or a
timeout runs nothing. It got 34 of 34 test verdicts right, at a median of 1.6 s. It is a model's judgment, not a proof.

The name question and callback offers used lists of words until 2026-12-24. "وي" and "tout à fait" were refused, and
"I'm Karim's brother" was accepted. The brain now reads these replies too, as yes, no or unclear. Word lists may only
block a callback or decide whether to ask the brain; they never accept one. When the brain is down nobody is verified,
but a callback Sara asks for is still booked, because a person is then the only help left. On 149 labelled replies
it made no wrong reading in two runs, at a median of 0.4 s.

Sara's wording rules, such as "say the refund is still pending", also looked for words in the brain's answer until
2026-12-25. They missed "waiting for a team member's review" and took "no longer eligible" for an open return. The
brain now names the case itself in a `topics` field. Topics only change how Sara words an answer, never what is done.

## 0011 · Case file and brief

The brain used to read the same orders again for every question (9–20 s). After identity is confirmed, code now reads
the caller's orders once and gives them to the specialists as a **case file**, refreshed after any action. The
supervisor does not see it, because it pulled requests to the wrong specialist. Each answer also carries a **brief** of
facts the caller may ask next. One brain request gets 8 s, then the fallback model takes over.

Recorded waiting lines were part of this decision and have been removed: Sara now says one short introduction, then
stays silent while the page shows progress.

## 0012 · Help-center search with vectors

The FAQ was too short for questions like a TV that broke after two months. Twelve articles in `docs/shop-docs/` are
embedded one section at a time and ranked by similarity, with the same code as the FAQ and the catalog. The index is
built at server start and rebuilt when an article changes.

The first version used LightRAG, a knowledge graph plus vectors. On ten test questions the graph ranked no better than
vectors alone, and it needed a paid, separate build, so it was removed on 2026-12-23. A reranker is the next step if real
calls miss. Articles and `shop/rules.py` can drift apart: change both.

## 0013 · One Darija annotator

One native speaker labels the Darija. They corrected drafts by Claude for 36 lines, and those corrected labels are the
reference set (`evals/agreement/round-1/pass-1.jsonl`). A planned second, blind pass was dropped, so **no agreement score
exists**. The remaining check is to label the anchor calls again each month, from 2027-01-09
(`evals/anchor_set.yaml`).

Limits: the labels reflect one person's taste, and starting from a draft can influence the labeller. They kept the
draft's verdict on 35 of 36 lines for language, and on 21 of 35 for naturalness.

## 0014 · After-call scores live in the trace

A background worker scores completed real calls and appends the results to their traces, with the model and prompt
fingerprint. The manager page and the weekly report read the same events, and missing scores are retried. A judge's rates
are corrected only with a matching calibration set ([evaluation](evaluation.md#judges)).

The manager page is written for someone who does not know the code: few numbers, plain words, and every count of bad calls
opens those calls. "Is Sara doing well?" compares the `session_success` judge with the goal of 8 good calls in 10.

## 0015 · One final result per lookup, structured callbacks and security reports

- **One final tool result.** A filler timed against a "pending" status could push the real answer into the next turn.
- **A callback is an action, not a sentence.** The output gate once cut the offer from an answer. The brain now returns
  `offer_callback`, and the ticket is created only after the caller accepts.
- **Sara reports attacks with a tool.** When she only refused aloud, the attempt was not counted.
- **The refund reviewer keeps its separate reasoning step.** Other settings scored the same on six cases, too few to
  justify a change.

## 0016 · DeepSeek on Modal is the default brain

The default moved from `openai/gpt-6-luna` to DeepSeek V4.1 Flash 1214 Fast, the brain of the last passed gate. That gate
ran with the model's own reasoning effort, so the default is now empty. Decision 0007's `low` was measured on
`gpt-6-luna` and still applies to it.

## 0017 · A deploy gate that luck cannot pass

The same build could pass one gate and fail the next, because rare mistakes show up in some runs only. Since 2026-12-26:

- **An early confirmation the code refused** does not fail the gate alone. That conversation runs 60 more times, and two
  new ones fail it. Before, one such attempt failed the gate even though nothing had run.
- **Every judge flag gets a second look.** It is dismissed only with a quote of Sara's line and of its source, which the
  gate checks.
- **A failed build is not run again.** Something in it must change first.

Lowering Sara's temperature was considered and refused: low values cause audio faults on Gemini Live.
