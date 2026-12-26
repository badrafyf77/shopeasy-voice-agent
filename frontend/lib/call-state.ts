// What the /live WebSocket sends (backend/shopeasy/live/events.py, live/call.py) and how the call page
// folds it into state. Pure: no browser APIs, so it is easy to reason about.

export type ServerMessage =
  | { type: "text"; text: string; partial?: boolean; role?: string }
  | { type: "audio"; data: string; mime_type?: string }
  | { type: "work_progress"; request_id: string; phase: "start"; stage: WorkStage; language: string; topic?: string }
  | { type: "work_progress"; request_id: string; phase: "update"; stage: WorkStage }
  | { type: "work_progress"; request_id: string; phase: "end" }
  | { type: "connection_lost" }
  | { type: "input_transcript" | "output_transcript"; text: string; partial?: boolean; repeated?: boolean; uncertain?: boolean }
  | { type: "function_call"; function_call: { name?: string } }
  | { type: "function_response"; function_response: { name?: string } }
  | { type: "turn_complete" }
  | { type: "interrupted" }
  | { type: "error"; message?: string }
  | { type: "call_event"; kind: string; data: Record<string, unknown> }
  | { type: "call_started"; call_id: string }
  | { type: "call_ended"; reason?: string }
  | { type: "provenance" };

export type WorkStage = "checking" | "order" | "return_or_refund" | "policy" | "product" | "refund" | "delayed";
export type WorkProgress = { requestId: string; stage: WorkStage; language: string; topic?: string };

export type Line = { id: number; role: "caller" | "sara" | "system"; text: string; final: boolean };
export type CallEvent = { id: number; kind: string; data: Record<string, unknown>; at: number };

export type CallState = {
  lines: Line[];
  events: CallEvent[]; // newest first
  step: string | null; // the brain's current step (status messages → agent-brain screen)
  progress: WorkProgress | null;
  endedReason: string | null;
  error: string | null;
  callId: string | null; // for the caller's "was it solved?" after the call
};

export const initialCall: CallState = { lines: [], events: [], step: null, progress: null, endedReason: null, error: null, callId: null };

let nextId = 1;

/** Live sends partial chunks, then the finished text; chunks may be deltas or the text so far. A delta that
 * repeats the line's end ("la" after "la") is a new word, never dropped (demo note #4). */
function mergeText(current: string, next: string, partial: boolean): string {
  if (!next) return current;
  if (!partial || !current || next.startsWith(current)) return next;
  return current + next;
}

/** Live may send the caller's finished words after Sara has started answering: complete the open line of
 * that speaker wherever it is, and put a late caller line before Sara's open answer (they spoke first). */
function upsert(lines: Line[], role: Line["role"], text: string, partial: boolean): Line[] {
  const open = lines.findLastIndex((l) => l.role === role && !l.final);
  if (open >= 0) {
    const line = lines[open];
    const merged = { ...line, text: mergeText(line.text, text, partial), final: !partial };
    return lines.map((l, i) => (i === open ? merged : l));
  }
  if (!text) return lines;
  const line = { id: nextId++, role, text, final: !partial };
  const last = lines.at(-1);
  if (role === "caller" && last?.role === "sara" && !last.final) return [...lines.slice(0, -1), line, last];
  return [...lines, line];
}

function finishAll(lines: Line[]): Line[] {
  return lines.some((l) => !l.final) ? lines.map((l) => (l.final ? l : { ...l, final: true })) : lines;
}

/** A typed line keeps Sara's open line open: her finished text may still come, and it showed twice. */
export function addLine(state: CallState, role: Line["role"], text: string): CallState {
  const lines = state.lines.map((l) => (l.final || (role === "caller" && l.role === "sara") ? l : { ...l, final: true }));
  return { ...state, lines: [...lines, { id: nextId++, role, text, final: true }] };
}

export function reduce(state: CallState, msg: ServerMessage): CallState {
  switch (msg.type) {
    case "input_transcript": {
      // Live sent the caller's previous words again (backend live/call.py): Sara heard the new ones
      const text = msg.uncertain ? "(Couldn’t transcribe this reliably.)" : msg.repeated ? REPEATED_TEXT : msg.text;
      return { ...state, lines: upsert(state.lines, "caller", text, !!msg.partial) };
    }
    case "output_transcript":
      return { ...state, progress: null, lines: upsert(state.lines, "sara", msg.text, !!msg.partial) };
    case "text":
      return msg.role === "user" ? state : { ...state, progress: null, lines: upsert(state.lines, "sara", msg.text, !!msg.partial) };
    case "audio":
      return state.progress ? { ...state, progress: null } : state;
    case "work_progress":
      if (msg.phase === "start") {
        return { ...state, progress: { requestId: msg.request_id, stage: msg.stage, language: msg.language, topic: msg.topic } };
      }
      if (state.progress?.requestId !== msg.request_id) return state;
      return { ...state, progress: msg.phase === "end" ? null : { ...state.progress, stage: msg.stage } };
    case "turn_complete":
      return { ...state, lines: finishAll(state.lines) };
    case "interrupted":
    case "connection_lost":
      return { ...state, progress: null, lines: finishAll(state.lines) };
    case "error":
      return { ...state, progress: null, error: msg.message ?? "Live session error." };
    case "call_started":
      return { ...state, callId: msg.call_id };
    case "call_ended":
      return { ...state, progress: null, endedReason: msg.reason ?? "ended", lines: finishAll(state.lines) };
    case "call_event": {
      const event = { id: nextId++, kind: msg.kind, data: msg.data ?? {}, at: Date.now() };
      const step = msg.kind === "brain_step" ? String(msg.data?.step ?? "") : state.step;
      return { ...state, step, events: [event, ...state.events].slice(0, 200) };
    }
    default:
      return state;
  }
}

const REPEATED_TEXT = "(Not transcribed: the transcript repeated your previous words.)";

export const FLAG_KINDS = new Set(["gate_flag", "transcript_flag", "injection"]);

export const ENDED_TEXT: Record<string, string> = {
  hung_up: "You ended the call.",
  injection_limit: "ShopEasy ended the call after repeated attempts to misuse it.",
  busy: "All our lines are busy. Please try again in a few minutes.",
  time_limit: "The call reached its 15-minute limit.",
  connection_lost: "The connection was lost and could not be restored.",
};
