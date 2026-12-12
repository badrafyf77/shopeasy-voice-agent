import { BACKEND_URL } from "@/lib/config";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const TOKEN_KEY = "shopeasy-admin-token";

/** The admin token lives in this tab only (sessionStorage): closing the tab logs out. */
export const adminToken = {
  get: () => (typeof window === "undefined" ? "" : (sessionStorage.getItem(TOKEN_KEY) ?? "")),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export async function api<T>(path: string, init: RequestInit & { admin?: boolean } = {}): Promise<T> {
  const { admin, headers, ...rest } = init;
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...rest,
    headers: { ...(admin ? { Authorization: `Bearer ${adminToken.get()}` } : {}), ...headers },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, typeof body.detail === "string" ? body.detail : res.statusText);
  }
  return res.json();
}

export type DemoCustomer = {
  customer_id: string;
  name: string;
  phone: string;
  language: string;
  orders: string[];
  situations: string[];
};
export type Notification = { id: number; title: string; body: string; created_at: string; read: boolean };
export type Refund = { refund_id: string; order_id: string; customer_id: string; amount_dh: number; method: string; account: string | null; reason: string; status: string; created_on: string };
export type Ticket = { ticket_id: string; call_id: string | null; customer_id: string | null; reason_code: string; summary: string; status: string; created_at: string };
export type SecurityEvent = { call_id: string; kind: string; data: Record<string, unknown>; at: string };
export type EvalRun = { run: string; model: string; splits: string; git: string; cost: number | null; n: number; score: number; hard_fails: number; p50_s?: number; p95_s?: number };

// The call review page (plan 12.6): one trace per call (backend observability/trace.py) and your labels.
export const STATES = ["Hear", "Delegate", "Route", "Select", "Args", "Exec", "Retrieve", "Answer", "Gate", "Relay", "Speak", "Act"] as const;
export type Verdict = "pass" | "fail" | "defer";
export type ReviewLabel = { call_id: string; verdict: Verdict; note: string; broke_turn: number | null; broke_state: string | null; modes?: string[]; guardrails?: Record<string, string>; at: string };
export type CallSummary = {
  call_id: string;
  started_at: string | null;
  duration_s: number;
  runner: string | null;
  caller_type: string | null;
  customer: string | null;
  language: string | null;
  outcome: string | null;
  turns: number;
  flags: number;
  verdict: { solved: boolean } | null;
  audio: boolean;
  cost_usd: number;
  label: ReviewLabel | null;
  judge_disagrees?: boolean;
  sample?: string | null;
  versions?: Record<string, string | null>;
};
export type ReviewAction = {
  action: "golden" | "judge" | "eval_bug";
  at: string;
  note: string;
  split?: "train" | "dev" | "test";
};
export type ShopCall = { specialist: string; tool: string; args: Record<string, unknown>; ms: number | null; error: string | null; output: string; retrieved: { id: string | number; rank: number }[] };
export type LmCall = { model: string; served: string | null; ms: number; tokens: number | null; cost: number | null; error: string | null };
export type BrainTurn = {
  turn: number;
  request_en: string;
  route: { name: string; args: Record<string, unknown> }[];
  specialists: string[];
  shop_calls: ShopCall[];
  answer: { say: string; facts: string[]; next_action: string; proposal_id: string | null };
  gate_flags: { kind: string; hard: boolean }[];
  lm: LmCall[];
  tokens: number;
  cost_usd: number;
  ms: number;
};
export type Trace = {
  call_id: string;
  started_at: string | null;
  duration_s: number;
  runner: string | null;
  caller_type: string | null;
  customer: string | null;
  versions: Record<string, string | null> | null;
  ended: { outcome: string | null; language: string | null; customer_id: string | null; ticket_id: string | null } | null;
  turns: { turn: number; role: "customer" | "sara"; text: string; at: string; repeated: boolean }[];
  steps: { turn: number; state: string | null; kind: string; at: string; data: Record<string, unknown> }[];
  brain_turns: BrainTurn[];
  raw: { dir: "in" | "out"; text: string; partial: boolean; at: string }[];
  audio: { file: string; seconds: number } | null;
  verdict: { solved: boolean } | null;
  monitoring?: Record<string, { fail: boolean; model: string | null; at: string }>;
  flags: Record<string, unknown>[];
  totals: { lm_calls: number; tokens: number; cost_usd: number; brain_ms: number[]; served_models: string[] };
};
