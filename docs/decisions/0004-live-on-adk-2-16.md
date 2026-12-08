# 0004: Gemini Live on ADK 2.16 (versions, streaming tools)

- Status: **accepted** (Phase 5, 2026-12-05). The model choice is decision 0005.
- Context: plan task 5.1 (check ADK against the candidate Live models) and ARCHITECTURE §3 (`ask_brain` and
  `transfer_to_human` as ADK streaming tools with a generated filler).
- Evidence: `backend/tests/spikes/test_spike_c_live_streaming_tool.py` (free, runs in CI). A scripted fake
  Live model (`backend/shopeasy/live/fake_live.py`) replaces Gemini, so ADK's real `run_live` flow runs.

## Versions
- `google-adk` 2.16.0 and `google-genai` 3.7.0 are installed, and both are the latest on PyPI
  (checked 2026-12-05). No upgrade is possible, so 5.1 comes down to which Live models the API key can use.
- ADK 2.16 handles GoAway itself: it keeps the last session-resumption handle and reconnects
  (`live/_live_llm_flow.py`). We only have to turn on `session_resumption` in `RunConfig`.
- `context_window_compression`, `realtime_input_config` (VAD), `input/output_audio_transcription`
  and `speech_config` are all plain `RunConfig` fields.

## Which Live models the key can use (checked 2026-12-05, free)
`models.list` shows **no** Live model for our key, so we opened an empty Live connection per name (no
instruction, no input, closed at once: no tokens).
- Connect: `gemini-4-live`, `gemini-3.8-live`, `gemini-2.5-flash-native-audio-preview-12-2025` (the 3
  candidates; the last is the real id of `gemini-2.5-flash-native-audio`) and `gemini-3.1-flash-live-preview`
  (the old `.env` default).
- Surprise: a raw `google-genai` 3.7 client opens Live on API **`v1`, which returns HTTP 404 for every
  model**. Live works on `v1beta`. ADK's `Gemini` model already uses `v1beta`, so the app is fine. Any
  script that uses `google-genai` directly for Live must set `HttpOptions(api_version="v1beta")`.

## What the spike showed (fake model, real ADK flow)

| Check | Result |
|---|---|
| Async-generator tool = streaming tool | ✅ ADK starts it in the background and at once sends `{"status": "The function is running asynchronously and the results are pending."}` as a full response, so the model can speak its filler |
| What happens to each value the tool yields | it goes to the model as a **partial** function response with **the same call id** (`send_tool_response` on Gemini) |
| Do the yielded results show up as `run_live` events? | ❌ only the "pending" response does. The UI and the harness must get the real `ask_brain` results from the code layer's observer, not from ADK events |
| Tool declaration | the docstring becomes the description the model sees |

## Choices made from this
- `ask_brain` stays a streaming tool (pending → filler → answer). `transfer_to_human` is a normal blocking
  tool: creating a ticket takes milliseconds, so a filler would only add a turn.
- When the brain answers with `next_action: handoff`, `ask_brain` creates the ticket in code. Live only
  relays the callback, so a handoff never depends on Live making one more tool call.
- ADK 2.16 builds tool declarations as JSON schema; `Literal` arguments (language, handoff reason) become
  `enum`s (`tests/live/test_sara.py`).
- Automatic VAD: the starter UI's manual `activity_start/end` signals are dropped by the backend.

## First real call (2026-12-05, `gemini-4-live`, free tier)
One typed call: the greeting cue, then "Salam, wach la livraison gratuite l Casablanca?". Real code
layer and MCP servers on a scratch shop copy, the free keyword fake brain (no OpenAI). Log and script:
`evals/reports/live-probe-20261205/`.

| Question | Answer |
|---|---|
| Does Live accept a later response on the same call id and speak it? | ✅ the pending response, then the answer as a partial response; Sara spoke the answer |
| Typed text turns (cues and customer text) | ✅ work on `gemini-4-live` |
| Delegation | ✅ `ask_brain(request_en="Is delivery free in Casablanca?", language="darija")`, customer words verbatim |
| Customer turn → first audio | 0.6 s ✅ |
| Customer turn → answer starts | ❌ **9 s** although the brain took 0.2 s: Sara spoke a filler *before* calling the tool (the call came 4.2 s after the question), then a second filler after "pending" |
| Filler content | ✅ no facts ("Khalik m3aya…", "Tanjawb m3ak…"), varied |
| Monitor | ✅ flagged the 3-sentence greeting (`too_many_sentences`) |

Fix (root cause in the instruction, `live/agent.py`): "call ask_brain at once, before you speak", and
the filler is tied to the pending/still_working result.

Second call, same two turns, after the fix (`gemini-4-live-v2.jsonl`):

| From the customer's question | Call 1 | Call 2 (fixed) |
|---|---|---|
| `ask_brain` called | +4.2 s | **+0.5 s** |
| first audio | +0.6 s | +1.3 s (the filler, after the call) |
| answer starts | +9.0 s | **+5.0 s** |
| spoken turns | 3 (filler, filler, answer) | 2 (filler, answer) |

The answer was in Darija this time ("livraison hiya gratuite 3la ga3 les commandes, f ay blasa") and the
greeting opened with "Salam, bonjour!" (still 3 sentences). One call per version: no statistics.

Still too slow for a fast answer: the brain was ready at +0.6 s, but the answer waited ~3.5 s for the filler
to finish, because ADK sends "pending" at once and the filler is always spoken in full (FAQ target: answer
starts < 2.5 s p50). With the real brain (p50 5.3 s in Phase 4) the filler mostly overlaps the wait. Options
for latency tuning (Phase 8.4): a shorter filler, or Gemini's NON_BLOCKING tool behavior so a ready
answer can cut in. The answer also opened with a filler-like phrase ("Ghir kanchoufu had l-mawdo3, walakin…").
Open, for the L2 dataset (examples, not rules): the greeting started with "Marhaban" and was 3
sentences; the Darija question (with French words) got an all-French answer.

## Still to check
- The other two candidates (5.8).
- A `still_working` update on a slow brain (only the 3 s path was untested here: the fake brain is fast).
