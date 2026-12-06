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
