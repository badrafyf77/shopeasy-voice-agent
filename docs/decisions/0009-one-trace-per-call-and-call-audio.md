# 0009: One trace per call, and real calls are recorded

- Status: **accepted** (Phase 12, 2026-12-08; Q1 and Q3 are your calls, EVALS-DESIGN §14)
- Context: a call was spread over three places: the call log (JSONL), MLflow (the brain's steps) and nothing for
  the audio. MLflow is also not reachable on this Mac (port 5000 returns 403, likely the AirPlay Receiver), so the
  brain's steps of the demo calls were lost. Demo notes #2 and #4 could not be settled without the audio.

## Decision
- **The call log is the trace.** Every runner writes it through the same `Observer`: a real call, the brain-text
  runner (L1 and the CLI), the Live-typed and Live-audio harnesses (L2, L3) and the simulator. The trace does not
  depend on MLflow; MLflow autolog stays on for the brain where it is reachable.
  - `call_started`: runner (`real`, `brain-text`, `live-typed`, `live-audio`), caller type (`person`, `script`,
    `simulator`), the hash of Sara's instruction and tool descriptions, the hash of the brain program (each
    predictor's instructions, field descriptions and demos, not its LM), and the model ids asked for.
  - `brain_turn` per `ask_brain`: the supervisor's route, each shop call (arguments, result or error, ms,
    FAQ/product ids with their rank), the answer before and after the gate, and every LM call with the model id
    the provider served, its ms, tokens and $.
  - `live_transcript` (Live's raw input and output messages, partial ones included), `live_served` (the Live
    model version), `sara_turn` (Sara's audio seconds next to her word count; under 0.5 words/s over 2 s raises
    a soft `speech_without_text` flag, demo note #4), `audio_saved`, `call_ended`, `caller_verdict`.
  - `observability/trace.py` `load_trace` joins them and tags each step with its pipeline state (`Hear` … `Act`).
- **Q1 = yes: real calls are recorded.** One stereo WAV per call in `data/call-audio/` (gitignored): the caller
  on the left, Sara on the right, on one timeline (Sara's chunks queue like the browser plays them; a barge-in
  cuts her track). `SHOPEASY_RECORD_CALLS=false` turns it off. The WAV is deleted with the call log after the
  retention days (30). Fake customers only; a friend who says a real name is recorded saying it, so tell them.
- **Q3 = a button.** After hanging up, the call page asks "Was your problem solved? Yes / No"
  (`POST /api/calls/{id}/verdict`, once per call). Sara does not ask: calls stay short and nothing is misheard.
- **Labels** (`data/reviews.jsonl`) are append-only: an edit is a new line, so the history stays. They are not
  purged with the call logs.

## Consequences
- Eval runs keep their traces next to the report (`evals/reports/<run>/traces/`, gitignored: large).
- Decided in Phase 13 (2026-12-08, your call): a call with a review label is never purged (its log and its
  audio); unlabelled calls still go after the retention days.
