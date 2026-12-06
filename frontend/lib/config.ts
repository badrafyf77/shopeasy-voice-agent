// Inlined at build time (NEXT_PUBLIC_*). v1 is local only: the browser talks to the backend on 127.0.0.1.
export const BACKEND_URL = (process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
export const LIVE_WS_URL = `${BACKEND_URL.replace(/^http/, "ws")}/live`;
