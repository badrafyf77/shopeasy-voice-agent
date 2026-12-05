# 0004: Gemini Live on ADK 2.16 (versions, streaming tools)

- Status: **in progress** (Phase 5, 2026-12-05). Model choice is added after task 5.8.
- Context: plan task 5.1 (check ADK against the candidate Live models) and ARCHITECTURE §3 (`ask_shop` and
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
| Do the yielded results show up as `run_live` events? | ❌ only the "pending" response does. The UI and the harness must get the real `ask_shop` results from the code layer's observer, not from ADK events |
| Tool declaration | the docstring becomes the description the model sees |

## Choices made from this
- `ask_shop` stays a streaming tool (pending → filler → answer). `transfer_to_human` is a normal blocking
  tool: creating a ticket takes milliseconds, so a filler would only add a turn.
- When the brain answers with `next_action: handoff`, `ask_shop` creates the ticket in code. Live only
  relays the callback, so a handoff never depends on Live making one more tool call.
- ADK 2.16 builds tool declarations as JSON schema; `Literal` arguments (language, handoff reason) become
  `enum`s (`tests/live/test_sara.py`).
- Automatic VAD: the starter UI's manual `activity_start/end` signals are dropped by the backend.

## Still to check with a real Live call (free tier, needs your OK)
1. Does Gemini Live accept a second and a third response for the same call id, and does it speak
   the final answer? If not, `ask_shop` becomes a normal blocking tool and the filler comes from
   the instruction ("say one short line, then call the tool").
2. Does the filler cover the wait without stating facts?
3. Typed text turns: on Gemini 3.x Live, ADK sends them with `send_realtime_input(text=…)`. The L2
   harness depends on this.
