/** Plain words for the codes the backend uses, so the page reads without knowing the code. */

const PROBLEMS: Record<string, string> = {
  "stage checks": "A step of the call went wrong",
  session_success: "The caller didn't get what they needed",
  answers_alone: "Sara answered without checking the shop",
  contradicts_itself: "Sara gave two opposite answers",
  yes_without_action: "The caller said yes but nothing was done",
  wrong_language: "Sara answered in the wrong language",
  waiting_talk: "Sara talked too much while checking",
  caller_words_lost: "Some of the caller's words are missing",
  darija_latin: "Darija was written in Latin letters",
  darija_unnatural: "The Darija didn't sound natural",
  echo: "Sara repeated the caller's words",
  gate_cut: "An answer was cut in the middle",
  gives_up_early: "Sara gave up too early",
  lookup_per_followup: "A follow-up question needed a new slow search",
  no_next_step: "The caller got no clear next step",
  someone_else_as_attack: "Someone helping a relative was treated as an attacker",
  wrong_order: "Sara picked the wrong order",
};
/** The AI judges (backend evals/monitoring_judges.py MODES), and what a pass means. */
export const JUDGES = {
  session_success: "The caller got what they needed",
  answers_alone: "Sara's answers came from the shop",
  contradicts_itself: "Sara didn't contradict herself",
};
const OUTCOMES: Record<string, string> = {
  resolved: "Solved",
  handoff: "Sent to a person",
  hung_up: "Caller hung up",
  time_limit: "Time limit reached",
  ended_injection: "Ended after repeated attacks",
};
const LANGUAGES: Record<string, string> = { darija: "Darija", fr: "French", en: "English", msa: "Standard Arabic", other: "Other" };
const REASONS: Record<string, string> = {
  asks_for_human: "Asked for a person",
  identity_failed: "Identity not confirmed",
  out_of_scope: "Something Sara can't handle",
  policy_exception: "Asks for an exception to the rules",
  safety_or_fraud: "Safety or fraud",
  escalation: "Unhappy or not solved",
};
export const VERDICTS = { pass: "Good", fail: "Bad", defer: "Skipped" } as const;
export const NO_CALLS = "No calls with this version of Sara yet. Choose \"All versions\" at the top to see older calls.";
export const LANGUAGE_CODES = Object.keys(LANGUAGES);

const readable = (code: string) => {
  const words = code.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};
export const problem = (code: string) => PROBLEMS[code] ?? readable(code);
export const outcome = (code: string | null) => (code ? (OUTCOMES[code] ?? readable(code)) : "Not finished");
export const language = (code: string) => LANGUAGES[code] ?? readable(code);
export const reason = (code: string) => REASONS[code] ?? readable(code);
export const method = readable;

export function alertText(kind: string, why: string | null) {
  if (kind === "injection") return "Someone tried to get around Sara's rules";
  if (why?.startsWith("pii:")) return kind === "gate_flag" ? "Private data was blocked before Sara said it" : "Private data appeared in Sara's words";
  return readable(why ?? kind);
}

/** 75 → "1:15", the way a player shows time. */
export const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
export const length = (seconds: number) => (seconds < 60 ? `${Math.round(seconds)} s` : `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`);

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const DATE_TIME = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
export const day = (iso: string) => DATE.format(new Date(iso));
export const when = (iso: string) => DATE_TIME.format(new Date(iso));
export function waiting(since: string) {
  const hours = Math.floor((Date.now() - new Date(since).getTime()) / 3_600_000);
  if (hours < 1) return "less than an hour";
  if (hours < 48) return `${hours} h`;
  return `${Math.floor(hours / 24)} days`;
}
