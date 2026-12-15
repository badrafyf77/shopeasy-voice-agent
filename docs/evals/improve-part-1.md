# Improve Part 1 · Voice and call UI

The [six-call voice batch](measure-voice-batch-1.md) is the baseline. Three opening transcripts contained only “Aleykum” or “Aleykum.” Five calls sent 18 waiting recordings, and one had spoken progress filler. These observations come from one tester and one recorded configuration.

## Greeting and waiting

The shipped Darija greeting recording identifies Sara and ShopEasy and says the call is recorded and transcribed. The caption had used a different greeting. The approved recording and its caption now share a definition, and the generated fallback uses the same wording. Two independent automated transcriptions agreed on the recording's content. The endpoint and recorded greeting tests check the caption, the exact asset, one send per call and the barge-in notice. The trace identifies which asset was sent and whether the server interrupted it. Physical playback requires a browser and audio output.

Lookups now have a silent, temporary progress indicator. A short lookup skips the indicator. When the lookup takes longer, its real stages update the same element in Darija, French, English or standard Arabic. The active request owns its updates. Completion, interruption, errors and disconnects clear the indicator. Operational details are behind the Call diagnostics disclosure. Historical waiting events remain readable in the evaluator. Live filler that begins during a lookup remains muted, and Sara's instructions now explicitly prohibit a spoken waiting phrase before the lookup.

## First caller turn

The three affected traces already contained abbreviated partial and final Live transcriptions. The browser recorder had captured speech after the greeting in all three. A separate transcription pass over the caller-only opening segments found a request or problem description after each greeting. This supports an upstream recognition failure in these samples. The UI was displaying the Live text it received.

| Replay | Original Live result | Gemini 4 Live replay with default and 850 ms silence windows |
|---|---|---|
| `37becac7` | Greeting fragment | Greeting and opening words of the request |
| `b0e37946` | Greeting fragment | Greeting only |
| `02147cb1` | Greeting fragment | Greeting and request about returning orders |
| Three comparison calls | Two recognizable requests and one unclear transcription | Both settings returned identical transcripts for each clip |

The replay streamed the isolated caller channel to Gemini 4 Live in 100 ms chunks. It excluded Sara's audio and ended the clip before her first reply. The longer silence setting did not improve these cases, so the call keeps its existing VAD configuration. Explicitly marking the speech boundaries and testing Gemini 3.8 Live each recovered the shoes request, but neither recovered the full late-order request. The separate transcription pass establishes that more speech was recoverable, with exact words still subject to Darija listening review.

The browser now initializes the microphone before starting the call. If permission is denied or still pending after three seconds, the caller can proceed and type. Capture continues as soon as permission is granted. The trace records the first received microphone frame and whether it arrived during the greeting, alongside the existing raw Live transcription events. This fixes the startup race. Recovery of all speech missing from Live's first transcript remains unresolved.

## Verification

- The backend suite passed 444 tests and nine subtests. The final targeted Live and harness run passed 31 tests.
- A provider-backed `/live` replay of the existing Darija cash-on-delivery fixture completed the greeting and request. Gemini Live transcribed the opening question. The trace contained one greeting send, one lookup start and finish, and zero waiting recordings.
- The production UI build and 13 Chromium checks passed. They cover delayed microphone permission, the typed call when permission is denied, progress title updates, and a late update after an answer.
- The browser checks use a simulated microphone and socket. A fresh call with a physical microphone and live playback remains the verification step for opening behavior under actual room acoustics.
