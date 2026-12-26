import { Ban, BellRing, Check, MessageCircle, PhoneForwarded, Search, TriangleAlert, UserCheck, type LucideIcon } from "lucide-react";

import { alertText, reason } from "@/components/manager/words";
import type { BrainTurn, Trace } from "@/lib/api";

export type Step = {
  at: number; // seconds into the call, when the step began
  icon: LucideIcon;
  title: string;
  detail?: string;
  tone?: "good" | "warn" | "bad";
  ms?: number;
  lookup?: BrainTurn;
  said?: boolean; // Sara's words: they can be played
  afterEnd?: boolean;
};
/** What happened after one caller message (or before the first one). */
export type Group = { turn: number; caller?: Trace["turns"][number]; steps: Step[]; notes: string[] };

// Plumbing: the words, the lookup or the next step already say it. The raw list for developers keeps them all.
const HIDDEN = new Set([
  "sara_turn", "brain_step", "ask_brain_progress", "waiting_line", "must_say", "live_served", "audio_saved", "greeting_sent", "caller_audio_started",
  "reply_audio_sent", "lookup_progress_sent", "lookup_started", "lookup_attempt", "lookup_finished", "lookup_resume", "lookup_intro_missing", "sentence_resumed",
]); // prettier-ignore

const NOTES: Record<string, string> = {
  too_long: "long answer",
  too_many_sentences: "many sentences at once",
  speech_without_text: "Sara spoke but her words were not written down",
  repeated_input: "the transcript repeated the caller's words",
  echo_of_sara: "the microphone picked up Sara's voice",
  unexpected_input_script: "the caller's words were hard to transcribe",
  reasoning_leak: "Sara's internal notes were removed",
  template_leak: "a template text was removed",
  competitor: "another shop's name was removed",
  url: "a web link was removed",
};
const AREAS: Record<string, string> = { orders: "orders", faq: "general questions", catalog: "products", returns_refunds: "returns and refunds" };
const SHOP: Record<string, string> = {
  list_my_orders: "Looked at the customer's orders",
  get_order: "Opened the order",
  track_delivery: "Checked the delivery",
  get_return_policy: "Read the return rules",
  search_faq: "Searched the FAQ",
  search_docs: "Searched the help pages",
  search_products: "Searched the products",
  get_product: "Opened the product",
  propose_cancellation: "Prepared a cancellation",
  propose_return: "Prepared a return",
  propose_refund: "Prepared a refund",
};
const NEXT: Record<string, string> = { confirm_action: "Sara asks the caller to agree", ask_customer: "Sara asks the caller for more", handoff: "Sara offers a person" };

type Words = [icon: LucideIcon, title: string, tone?: Step["tone"], detail?: string];
/** Sara's own actions, by "tool status". */
const ACTIONS: Record<string, (d: Record<string, unknown>) => Words> = {
  "verify_customer confirm_name": (d) => [UserCheck, "Found the customer by phone number", undefined, d.first_name ? String(d.first_name) : undefined],
  "verify_customer not_found": (d) => [UserCheck, "No customer has this phone number", "warn", left(d)],
  "confirm_identity verified": () => [UserCheck, "Identity confirmed", "good"],
  "confirm_identity not_confirmed": (d) => [UserCheck, "Identity not confirmed", "warn", left(d)],
  "confirm_action done": (d) => [Check, `Done: ${text(d.type ?? "the action")}`, "good", d.order_id ? `Order ${d.order_id}` : undefined],
  "confirm_action needs_confirmation": () => [Ban, "Did nothing yet: the caller had not clearly agreed", "warn"],
  "confirm_action not_confirmed_by_customer": () => [Ban, "Did nothing: the caller did not agree"],
  "confirm_action failed": (d) => [TriangleAlert, "The action failed", "bad", d.reason ? text(d.reason) : undefined],
  "recap_answer recap": () => [MessageCircle, "Took the last answer again, to repeat it"],
  "ask_brain already_asked": () => [Search, "Same question again: no new lookup"],
  "ask_brain retrying": () => [TriangleAlert, "The lookup took too long, so Sara tried again", "warn"],
  "ask_brain timeout": () => [TriangleAlert, "The lookup took too long and was stopped", "bad"],
  "ask_brain technical_problem": () => [TriangleAlert, "The lookup failed", "bad"],
  "ask_brain provider_unavailable": () => [TriangleAlert, "The AI service was not available", "bad"],
};
const left = (d: Record<string, unknown>) => (d.attempts_left === undefined ? undefined : `${d.attempts_left} tries left`);
const text = (code: unknown) => String(code).replaceAll("_", " ");
const sentence = (code: unknown) => text(code).replace(/^./, (c) => c.toUpperCase());

export const shopStep = (tool: string) => SHOP[tool] ?? sentence(tool);
export const nextStep = (b: BrainTurn) => NEXT[b.answer.next_action];
/** How long a step took: under a tenth of a second reads as "instant". */
export const took = (ms: number) => (ms < 100 ? "instant" : `${(ms / 1000).toFixed(1)} s`);

function words(kind: string, d: Record<string, unknown>): Words | null {
  switch (kind) {
    case "tool_call": {
      // the lookup itself, and the callback, have their own events with more to say
      if (d.status === "answered" || d.status === "ticket_created" || d.status === "lookup_superseded") return null;
      const known = ACTIONS[`${d.tool} ${d.status}`];
      return known ? known(d) : [Check, sentence(d.tool), undefined, d.status ? text(d.status) : undefined];
    }
    case "brain_turn": {
      const b = d as unknown as BrainTurn;
      const areas = b.specialists.map((s) => AREAS[s] ?? text(s)).join(", ");
      if (b.unfinished) return [Search, "Lookup stopped before an answer"]; // the warning is on what stopped it
      return [Search, areas ? `Looked up ${areas}` : "Worked out the answer"];
    }
    case "case_file":
      return [Search, "Loaded the customer's orders", undefined, (d.orders as string[] | undefined)?.join(" · ")];
    case "confirm_check":
      return [Check, d.confirmed ? "Checked that the caller agreed: yes" : "Checked that the caller agreed: no", d.confirmed ? "good" : undefined];
    case "reply_read":
      return [Check, `Read the caller's reply: ${text(d.answer)}`];
    case "proposal_withdrawn":
      return [Ban, `Dropped the ${text(d.action ?? "action")}: the caller changed their mind`];
    case "lookup_cancelled":
      return [Ban, "Stopped a lookup that was no longer needed"];
    case "handoff":
      return [PhoneForwarded, "Asked a person to call back", undefined, `${reason(String(d.reason))} · ${d.ticket_id}`];
    case "injection":
      return [TriangleAlert, alertText(kind, null), "bad", d.evidence ? `“${d.evidence}”` : undefined];
    case "live_fallback":
      return [TriangleAlert, "The main voice service failed, the backup took over", "warn"];
    case "limit":
      return [BellRing, d.kind === "call_time_warning" ? "Close to the time limit" : sentence(d.kind), "warn"];
    case "gate_flag":
    case "transcript_flag":
      return [TriangleAlert, alertText(kind, String(d.kind)), "bad"];
    default:
      return [Check, sentence(kind)]; // a new kind of event shows by its name instead of going missing
  }
}

/** The steps in the order they began, each under the last caller message before it. The log's own order and turn
 * tell when a step ended: a slow lookup would show after the messages that came while it ran. */
export function timeline(trace: Trace): Group[] {
  const began = new Date(trace.started_at ?? 0).getTime();
  const groups: Group[] = [{ turn: 0, steps: [], notes: [] }];
  for (const t of trace.turns) if (t.role === "customer") groups.push({ turn: t.turn, caller: t, steps: [], notes: [] });
  const steps: Step[] = [];
  let line = 0; // the transcript events are `turns`, in the same order
  let said: Step | undefined;
  for (const { turn, kind, at, data, after_end } of trace.steps) {
    if (kind === "transcript") {
      const t = trace.turns[line++];
      if (t.role === "customer") continue;
      said = { at: t.start, icon: MessageCircle, title: "Sara said", detail: t.text || "…", said: true };
      steps.push(said);
      continue;
    }
    if (kind === "sara_turn" && data.interrupted && said) said.title = "Sara said, until the caller spoke over her";
    if (HIDDEN.has(kind)) continue;
    if ((kind === "gate_flag" || kind === "transcript_flag") && !data.hard) {
      const note = NOTES[String(data.kind)] ?? text(data.kind);
      const notes = groups.find((g) => g.turn === turn)?.notes;
      if (notes && !notes.includes(note)) notes.push(note);
      continue;
    }
    const w = words(kind, data);
    if (!w) continue;
    // a lookup that failed is one step from its start; what Sara did about it comes when it stopped
    const ms = typeof data.ms === "number" && data.tool !== "ask_brain" ? data.ms : undefined;
    steps.push({
      at: Math.max(0, (new Date(at).getTime() - began - (ms ?? 0)) / 1000),
      icon: w[0],
      title: w[1],
      tone: w[2],
      detail: w[3],
      ms,
      lookup: kind === "brain_turn" ? (data as unknown as BrainTurn) : undefined,
      afterEnd: after_end,
    });
  }
  steps.sort((a, b) => a.at - b.at);
  for (const step of steps) (groups.findLast((g) => !g.caller || g.caller.start <= step.at) ?? groups[0]).steps.push(step);
  return groups.filter((g) => g.caller || g.steps.length > 0);
}
