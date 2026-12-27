import { expect, test, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";

const API = "http://127.0.0.1:8000";

const CUSTOMERS = [
  {
    customer_id: "C001",
    name: "Yasmine Alaoui",
    phone: "0607109922",
    language: "darija",
    orders: ["SE-100001", "SE-100002"],
    situations: ["status_shipped", "payment_cod"],
  },
];

async function mockDemo(page: Page) {
  await page.route(`${API}/api/demo/customers`, (r) => r.fulfill({ json: { customers: CUSTOMERS } }));
  await page.route(`${API}/api/demo/customers/*/inbox`, (r) =>
    r.fulfill({ json: { notifications: [{ id: 1, title: "Refund approved", body: "On its way.", created_at: "2026-12-01T10:00:00", read: false }] } }),
  );
}

test("a call shows the conversation and Sara's lookup, sends the picked customer's number, and ends cleanly", async ({ page }) => {
  await mockDemo(page);
  const fromBrowser: Array<{ type: string; text?: string }> = [];
  let advance = () => {};
  let answer = () => {};
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara", partial: true }));
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara mn ShopEasy.", partial: false }));
    ws.send(JSON.stringify({ type: "turn_complete" }));
    ws.onMessage((raw) => {
      const msg = JSON.parse(String(raw));
      fromBrowser.push(msg);
      if (msg.type !== "text" || msg.text === CUSTOMERS[0].phone) return;
      ws.send(JSON.stringify({ type: "function_call", function_call: { name: "ask_brain" } }));
      ws.send(JSON.stringify({ type: "work_progress", phase: "start", request_id: "lookup-1", stage: "checking", language: "darija", topic: "توصيل الطاجين" }));
      advance = () => {
        ws.send(JSON.stringify({ type: "work_progress", phase: "update", request_id: "lookup-1", stage: "order" }));
      };
      answer = () => {
        ws.send(JSON.stringify({ type: "output_transcript", text: "Commande dyalek tsiftat.", partial: false }));
        ws.send(JSON.stringify({ type: "work_progress", phase: "end", request_id: "lookup-1" }));
        advance(); // a late update must not bring the indicator back
        ws.send(JSON.stringify({ type: "turn_complete" }));
      };
      ws.send(JSON.stringify({ type: "call_event", kind: "brain_step", data: { step: "supervisor" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "brain_step", data: { step: "orders" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "tool_call", data: { tool: "ask_brain", ms: 812, status: "answered" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "gate_flag", data: { kind: "pii", hard: true } }));
      ws.send(JSON.stringify({ type: "function_response", function_response: { name: "ask_brain" } }));
    });
  });

  await page.goto("/call");
  await expect(page.getByText("Yasmine Alaoui")).toBeVisible();
  await page.getByText("Yasmine Alaoui").click();
  await expect(page.getByText("Refund approved")).toBeVisible();
  await expect(page.getByText("Order on its way")).toBeVisible();
  await expect(page.getByText("payment_cod")).toHaveCount(0);

  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("Salam, m3ak Sara mn ShopEasy.")).toBeVisible();
  await expect(page.getByRole("timer")).toHaveText("0:01");
  const sendNumber = page.getByRole("button", { name: "Send my number" });
  await sendNumber.click();
  await expect(page.getByLabel("Transcript").getByText("0607109922")).toBeVisible();
  await expect(sendNumber).toHaveCount(0);
  expect(fromBrowser.filter((m) => m.type === "text")).toEqual([{ type: "text", text: "0607109922" }]);
  await page.getByLabel("Message to Sara").fill("fin wslat commande dyali?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("fin wslat commande dyali?")).toBeVisible();
  const working = page.getByTestId("sara-working");
  await expect(working).toContainText("كنراجع التفاصيل");
  await expect(working).toHaveAttribute("dir", "rtl");
  await expect(working.getByText("توصيل الطاجين")).toBeVisible();
  await expect(working.locator("p").first()).toHaveCSS("font-size", "20px");
  advance();
  await expect(working).toContainText("كنشوف الكوموند ديالك");
  answer();
  await expect(page.getByText("Commande dyalek tsiftat.")).toBeVisible();
  await expect(working).toHaveCount(0);
  await expect(page.getByText("ask_brain")).toHaveCount(0); // the tools' names are for the manager's call record

  // The fake microphone streams 16 kHz PCM chunks through the worklet.
  await expect.poll(() => fromBrowser.filter((m) => m.type === "audio").length).toBeGreaterThan(0);

  await page.getByRole("button", { name: "End call" }).click();
  await expect(page.getByText("You ended the call.")).toBeVisible();
  await expect.poll(() => fromBrowser.some((m) => m.type === "close")).toBe(true);
});

test("the opening waits for microphone setup and the blocked caller can still type", async ({ page }) => {
  await mockDemo(page);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => new Promise((_, reject) => {
      document.addEventListener("deny-test-microphone", () => reject(new Error("denied")), { once: true });
      document.dispatchEvent(new Event("requested-test-microphone"));
    });
    document.addEventListener("requested-test-microphone", () => {
      document.documentElement.dataset.testMicRequested = "true";
    });
  });
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara.", partial: false }));
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-test-mic-requested", "true");
  await expect(page.getByText("Salam, m3ak Sara.")).toHaveCount(0);
  await page.evaluate(() => document.dispatchEvent(new Event("deny-test-microphone")));
  await expect(page.getByText("Salam, m3ak Sara.")).toBeVisible();
  await expect(page.getByLabel("Message to Sara")).toBeEnabled();
  await expect(page.getByText("the microphone is blocked")).toBeVisible();
});

test("after a reconnect the caller can send their number again", async ({ page }) => {
  await mockDemo(page);
  let calls = 0;
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    calls++;
    ws.onMessage((raw) => { if (calls === 1 && JSON.parse(String(raw)).type === "text") ws.close(); });
  });
  await page.goto("/call");
  await page.getByText("Yasmine Alaoui").click();
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  const sendNumber = page.getByRole("button", { name: "Send my number" });
  await sendNumber.click();
  await expect(page.getByText("Reconnecting: this starts a new call.")).toBeVisible();
  await expect(sendNumber).toBeVisible();
  expect(calls).toBe(2);
});

test("on a phone the call button is on the first screen, and a long chat scrolls inside the call", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 700 });
  await mockDemo(page);
  let more = () => {};
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    const line = (text: string) => ws.send(JSON.stringify({ type: "output_transcript", text, partial: false }));
    for (let i = 1; i <= 20; i++) line(`Line ${i} from Sara.`);
    more = () => line("The newest line.");
  });
  await page.goto("/call");
  await page.setViewportSize({ width: 320, height: 700 }); // the smallest phones
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.setViewportSize({ width: 390, height: 700 });
  const start = page.getByRole("button", { name: "Call ShopEasy" });
  await expect(start).toBeInViewport();
  await page.evaluate(() => window.scrollTo(0, 60));
  await start.click();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await expect(page.getByText("Line 20 from Sara.")).toBeInViewport();
  await expect(page.getByRole("button", { name: "End call" })).toBeInViewport();
  await expect(page.getByLabel("Message to Sara")).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);

  // reading earlier messages: a new one does not pull the chat back down
  await page.getByLabel("Transcript").evaluate((el) => el.scrollTo(0, 0));
  await expect(page.getByText("Line 1 from Sara.")).toBeInViewport();
  more();
  await expect(page.getByText("The newest line.")).toBeAttached();
  await expect(page.getByText("Line 1 from Sara.")).toBeInViewport();
});

test("repeated short-lived connections exhaust the retry budget", async ({ page }) => {
  await mockDemo(page);
  let attempts = 0;
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    attempts++;
    ws.onMessage(() => ws.close());
  });

  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("The connection was lost and could not be restored.")).toBeVisible({
    timeout: 15_000,
  });
  expect(attempts).toBe(4);
});

test("the speaking bubble ignores noise and appears for speech on the microphone", async ({ page }) => {
  await mockDemo(page);
  const speech = await readFile("../backend/shopeasy/live/greeting.pcm", "base64");
  await page.addInitScript((speech) => {
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext({ sampleRate: 24000 });
      const mic = audio.createMediaStreamDestination();
      const tone = audio.createOscillator();
      tone.connect(mic);
      tone.start();
      document.addEventListener("play-test-speech", () => {
        tone.stop();
        const bytes = Uint8Array.from(atob(speech), (char) => char.charCodeAt(0));
        const pcm = new Int16Array(bytes.buffer);
        const buffer = audio.createBuffer(1, pcm.length, 24000);
        buffer.copyToChannel(Float32Array.from(pcm, (sample) => sample / 32768), 0);
        const source = audio.createBufferSource();
        source.buffer = buffer;
        source.connect(mic);
        source.start(0, 0, 2.4); // the whole clip outlasts the wait for the bubble to hide
      }, { once: true });
      await audio.resume();
      return mic.stream;
    };
  }, speech);
  let audioFrames = 0;
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.onMessage((raw) => { if (JSON.parse(String(raw)).type === "audio") audioFrames++; });
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect.poll(() => audioFrames).toBeGreaterThan(11);
  const speaking = page.getByRole("status", { name: "You are speaking" });
  await expect(speaking).toBeHidden();

  await page.evaluate(() => document.dispatchEvent(new Event("play-test-speech")));
  await expect(speaking).toBeVisible();
  await expect(speaking).toBeHidden();
});

test("a caller transcript that arrives after Sara starts answering is shown once, before her answer", async ({ page }) => {
  await mockDemo(page);
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    // Seen on real Live: the caller's finished transcript comes after Sara's first words.
    ws.send(JSON.stringify({ type: "output_transcript", text: "Pourriez-vous", partial: true }));
    ws.send(JSON.stringify({ type: "input_transcript", text: "Salam.", partial: false }));
    ws.send(JSON.stringify({ type: "output_transcript", text: " me donner votre numéro ?", partial: true }));
    ws.send(JSON.stringify({ type: "output_transcript", text: "Pourriez-vous me donner votre numéro ?", partial: false }));
    ws.send(JSON.stringify({ type: "turn_complete" }));
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  const transcript = page.getByLabel("Transcript");
  await expect(transcript.getByText("Pourriez-vous me donner votre numéro ?")).toHaveCount(1);
  await expect(transcript.getByText("Salam.")).toHaveCount(1);
  await expect(transcript).toHaveText(/Salam\..*Pourriez-vous me donner votre numéro \?/);
});

test("live messages keep Arabic and Latin text in reading order", async ({ page }) => {
  await mockDemo(page);
  const caller = "fin wslat commande dyali?";
  const reply = "وصلك SE-100001 نهار 2026-12-14.";
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "input_transcript", text: caller, partial: false }));
    ws.send(JSON.stringify({ type: "input_transcript", text: "सर वालेकुम", partial: false, uncertain: true }));
    ws.send(JSON.stringify({ type: "output_transcript", text: reply, partial: false }));
    ws.send(JSON.stringify({ type: "turn_complete" }));
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  const transcript = page.getByLabel("Transcript");
  await expect(transcript.locator("[dir=ltr]").filter({ hasText: caller })).toHaveText(caller);
  await expect(transcript.getByText("Couldn’t transcribe this reliably.")).toBeVisible();
  const mixed = transcript.locator("p[dir=rtl]");
  await expect(mixed).toHaveText(reply);
  const latinRuns = mixed.locator("bdi[dir=ltr]");
  await expect(latinRuns).toHaveText(["SE-100001", "2026-12-14"]);
  const [order, date] = await latinRuns.evaluateAll((nodes) =>
    nodes.map((node) => node.getBoundingClientRect().x),
  );
  expect(order).toBeGreaterThan(date);
});

test("a line typed while Sara is still speaking does not show her words twice", async ({ page }) => {
  await mockDemo(page);
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    // Seen on a real call: the chunks already spell the whole greeting, and its finished text comes after the
    // caller typed (sent below)
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara", partial: true }));
    ws.send(JSON.stringify({ type: "output_transcript", text: " mn ShopEasy.", partial: true }));
    ws.onMessage((m) => {
      if (String(m).includes("0607109922")) {
        ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara mn ShopEasy.", partial: false }));
        ws.send(JSON.stringify({ type: "turn_complete" }));
      }
    });
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  const box = page.getByRole("textbox", { name: "Message to Sara" });
  await box.fill("my number is 0607109922");
  await box.press("Enter");
  const transcript = page.getByLabel("Transcript");
  await expect(transcript.getByText("Salam, m3ak Sara mn ShopEasy.")).toHaveCount(1);
  await expect(transcript.getByText("my number is 0607109922")).toHaveCount(1);
});

test("ShopEasy ending the call is shown to the caller", async ({ page }) => {
  await mockDemo(page);
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "call_ended", reason: "injection_limit" }));
    ws.close();
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("ShopEasy ended the call after repeated attempts")).toBeVisible();
  await expect(page.getByRole("button", { name: "Call again" })).toBeVisible();
});

test("a caller is told when all lines are busy, without a retry", async ({ page }) => {
  await mockDemo(page);
  let calls = 0;
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    calls++;
    ws.send(JSON.stringify({ type: "call_ended", reason: "busy" }));
    ws.close();
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("All our lines are busy.")).toBeVisible();
  await page.waitForTimeout(1200); // the first retry would come after 1 s
  expect(calls).toBe(1);
});

const NO_CALLS = {
  calls: 0, days: [], evaluators: [], safety_alerts: [],
  product: { handoffs: 0, median_duration_s: null, median_reply_s: null, replies: 0, reply_calls: 0 },
}; // prettier-ignore
const VERSIONS = {
  versions: [
    { id: "new", number: 3, latest: true, since: null, calls: 0 },
    { id: "old", number: 2, latest: false, since: "2026-12-12T09:00:00Z", calls: 7 },
  ],
}; // prettier-ignore

test("the manager logs in, finishes a refund whose payment failed, and closes a ticket", async ({ page }) => {
  let refunds = [
    { refund_id: "RF-1A2B3C4D", order_id: "SE-100012", customer_id: "C003", amount_dh: 450, method: "card", account: null, reason: "cancelled order", status: "pending_approval", created_on: "2026-12-01" },
  ];
  let tickets = [
    { ticket_id: "TK-1A2B3C4D", call_id: "c1", customer_id: "C003", reason_code: "delivery_problem", summary: "EN: late parcel\nFR: colis en retard", status: "open", created_at: "2026-12-01T10:00:00" },
  ];
  const auth: string[] = [];
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    auth.push(req.headers()["authorization"] ?? "");
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const path = new URL(req.url()).pathname;
    if (path.endsWith("/decision")) {
      expect(req.postDataJSON()).toEqual({ approve: true });
      if (refunds[0].status === "pending_approval") {
        refunds = [{ ...refunds[0], status: "approved" }]; // decided, then the payment failed
        return route.fulfill({ status: 502, json: { detail: "The refund is not finished. Try again." } });
      }
      refunds = [];
      return route.fulfill({ json: { refund: { refund_id: "RF-1A2B3C4D", status: "paid" } } });
    }
    if (path === "/api/manager/tickets/TK-1A2B3C4D/close") {
      tickets = [];
      return route.fulfill({ json: { ticket_id: "TK-1A2B3C4D", status: "closed" } });
    }
    const body: Record<string, object> = {
      "/api/manager/refunds": { refunds },
      "/api/manager/tickets": { tickets },
      "/api/manager/versions": VERSIONS,
      "/api/manager/monitoring": NO_CALLS,
    };
    return route.fulfill({ json: body[path] });
  });

  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("wrong");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText("Wrong password. Please try again.")).toBeVisible();
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();

  await page.getByRole("button", { name: "1 refund waits for your decision" }).click();
  await expect(page.getByText("RF-1A2B3C4D")).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("approved, not paid yet")).toBeVisible();
  await expect(page.getByRole("button", { name: "Reject" })).toHaveCount(0);
  await page.getByRole("button", { name: "Pay now" }).click();
  await expect(page.getByText("Nothing waiting.")).toBeVisible();

  await page.getByRole("tab", { name: "Callbacks" }).click();
  await expect(page.getByText("late parcel", { exact: true })).toBeVisible();
  await expect(page.getByText("colis en retard", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Called back" }).click();
  await expect(page.getByText("Nobody to call back.")).toBeVisible();

  // logging out while a refresh is still loading: its answer does not open the desk again
  const held = Promise.withResolvers<void>();
  await page.route(`${API}/api/manager/refunds`, async (route) => {
    await held.promise;
    await route.fallback();
  });
  await page.getByRole("button", { name: "Refresh" }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByLabel("Admin token")).toBeVisible();
  const late = page.waitForResponse(`${API}/api/manager/refunds`);
  held.resolve();
  await (await late).finished();
  await page.waitForTimeout(200);
  await expect(page.getByLabel("Admin token")).toBeVisible();
});

test("after the call the caller says whether the problem was solved", async ({ page }) => {
  await mockDemo(page);
  const id = "0b8f1c2e-1111-4222-8333-944455556666";
  const verdicts: unknown[] = [];
  await page.route(`${API}/api/calls/${id}/verdict`, (r) => {
    verdicts.push(r.request().postDataJSON());
    return r.fulfill({ json: { ok: true } });
  });
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "call_started", call_id: id }));
    ws.send(JSON.stringify({ type: "call_ended", reason: "time_limit" }));
    ws.close();
  });
  await page.goto("/call");
  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  const question = page.getByRole("group", { name: "Was your problem solved?" });
  await question.getByRole("button", { name: "No" }).click();
  await expect(page.getByText("Thank you for your answer.")).toBeVisible();
  expect(verdicts).toEqual([{ solved: false }]);
});

/** A stereo WAV: the caller (left) speaks in the first half, Sara (right) in the second. */
function stereoWav(seconds: number) {
  const rate = 16000;
  const n = seconds * rate;
  const wav = Buffer.alloc(44 + n * 4);
  wav.write("RIFF", 0); wav.writeUInt32LE(36 + n * 4, 4); wav.write("WAVEfmt ", 8); wav.writeUInt32LE(16, 16);
  wav.writeUInt16LE(1, 20); wav.writeUInt16LE(2, 22); wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 4, 28);
  wav.writeUInt16LE(4, 32); wav.writeUInt16LE(16, 34); wav.write("data", 36); wav.writeUInt32LE(n * 4, 40); // prettier-ignore
  for (let i = 0; i < n; i++) wav.writeInt16LE(Math.round(8000 * Math.sin(i / 6)), 44 + i * 4 + (i < n / 2 ? 0 : 2));
  return wav;
}

test("the manager listens to each side of a call, reads it as a chat, and reviews it", async ({ page }) => {
  await page.addInitScript(() => {
    const gains: GainNode[] = [];
    const create = AudioContext.prototype.createGain;
    AudioContext.prototype.createGain = function () {
      const gain = create.call(this);
      gains.push(gain);
      return gain;
    };
    Object.assign(window, { heard: () => gains.slice(-2).map((g) => g.gain.value) }); // [caller, Sara]
  });
  const labels: Record<string, Record<string, unknown>[]> = { "call-a": [], "call-b": [] };
  const summary = (call_id: string) => ({
    call_id, started_at: "2026-12-08T15:00:00+00:00", duration_s: 42.1, customer: "C012", language: "darija", outcome: "handoff",
    preview: `fin wslat ${call_id}?`, safety: call_id === "call-b", verdict: { solved: false }, label: labels[call_id].at(-1) ?? null, judge_fail: call_id === "call-a" ? true : null,
  }); // prettier-ignore
  const brainTurn = {
    turn: 1, request_en: "Where is order SE-100136?", route: [{ name: "ask_orders", args: { question: "where" } }], specialists: ["orders"],
    shop_calls: [{ specialist: "orders", tool: "track_delivery", args: { order_id: "SE-100136" }, ms: 12, error: null, output: "{\"late\": true}", retrieved: [] }],
    answer: { say: "Order SE-100136 is late.", facts: [], next_action: "none", proposal_id: null }, gate_flags: [],
    lm: [{ model: "openai/gpt-6-luna", served: "gpt-6-luna-2026-11-20", ms: 2400, tokens: 900, cost: 0.0021, error: null }],
    tokens: 900, cost_usd: 0.0021, ms: 3000,
  }; // prettier-ignore
  const step = (second: number, turn: number, kind: string, data: object) => ({ turn, kind, data, state: null, after_end: false, at: `2026-12-08T15:00:0${second}+00:00` });
  const trace = (call_id: string) => ({
    call_id, started_at: "2026-12-08T15:00:00+00:00", duration_s: 42.1, runner: "real", caller_type: "person", customer: null,
    versions: { sara: "a1b2c3d4e5f6", brain: "0f9e8d7c6b5a", live_model: "gemini-4-live" },
    ended: { outcome: "handoff", language: "darija", customer_id: "C012", ticket_id: "TK-1" },
    turns: [
      { turn: 0, role: "sara", text: "Salam, bonjour, معكم سارة من ShopEasy، الطلب ديال ZenBook 14 laptop ب 8,990 درهم.", at: "2026-12-08T15:00:01+00:00", repeated: false, start: 0, wait: null },
      { turn: 1, role: "customer", text: "fin wslat SE-100136?", at: "2026-12-08T15:00:05+00:00", repeated: false, start: 2, wait: 1.3 },
      { turn: 1, role: "sara", text: "Ghadi twsel 3 décembre.", at: "2026-12-08T15:00:09+00:00", repeated: false, start: 5, wait: null },
      { turn: 2, role: "customer", text: "Merci.", at: "2026-12-08T15:00:07+00:00", repeated: false, start: 6.5, wait: null },
    ],
    // as the log has them: a step is written when it ends, so the lookup comes after what was said meanwhile, under the next message
    steps: [
      step(1, 0, "transcript", { role: "sara" }), step(3, 1, "transcript", { role: "customer" }), step(3, 1, "brain_step", { step: "supervisor" }),
      step(4, 1, "tool_call", { tool: "verify_customer", ms: 20, status: "not_found", attempts_left: 2 }),
      step(6, 1, "transcript", { role: "sara" }), step(7, 2, "transcript", { role: "customer" }), step(7, 2, "brain_turn", brainTurn), step(7, 1, "tool_call", { tool: "ask_brain", ms: 3100, status: "answered" }),
      step(8, 1, "transcript_flag", { kind: "too_long", hard: false }), step(9, 2, "transcript_flag", { kind: "pii:MA_PHONE", hard: true }),
    ],
    brain_turns: [brainTurn],
    raw: [{ dir: "out", text: "Ghadi", partial: true, at: "2026-12-08T15:00:08.100+00:00" }],
    audio: null, verdict: { solved: false }, monitoring: {
      waiting_talk: { fail: true, model: null, at: "", why: [] }, answers_alone: { fail: false, model: "judge", at: "", why: [] },
      session_success: { fail: true, model: "judge", at: "", why: ["The caller got no delivery date."] },
    },
    flags: [{ kind: "transcript_flag", reason: "speech_without_text", hard: false, turn: 1 }],
    totals: { lm_calls: 1, tokens: 900, cost_usd: 0.0021, brain_ms: [3050], served_models: ["gpt-6-luna-2026-11-20"] },
  }); // prettier-ignore
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const url = new URL(req.url());
    const id = url.pathname.split("/")[4];
    if (url.pathname.endsWith("/audio")) return route.fulfill({ contentType: "audio/wav", body: stereoWav(8) });
    if (url.pathname.endsWith("/label")) {
      const label = { call_id: id, ...req.postDataJSON(), at: `2026-12-08T15:0${labels[id].length}:00Z` };
      labels[id].push(label);
      return route.fulfill({ json: { label, labels: labels[id] } });
    }
    if (url.pathname === "/api/manager/calls") {
      const calls = url.searchParams.get("failure_tag") === "echo" ? [] : ["call-a", "call-b"].map(summary);
      return route.fulfill({ json: { calls, left: calls.filter((c) => !c.label).length, modes: ["answers_alone", "echo"] } });
    }
    const levels = (from: number) => Array.from({ length: 80 }, (_, i) => (i >= from && i < from + 40 ? 5000 : 0));
    if (id) return route.fulfill({ json: { trace: trace(id), sound: id === "call-a" ? { step: 0.1, caller: levels(0), sara: levels(40) } : null, labels: labels[id] } });
    const empty: Record<string, object> = { "/api/manager/refunds": { refunds: [] }, "/api/manager/tickets": { tickets: [] }, "/api/manager/versions": VERSIONS, "/api/manager/monitoring": NO_CALLS };
    return route.fulfill({ json: empty[url.pathname] });
  });
  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("tab", { name: "Calls" }).click();

  const record = page.getByRole("article", { name: "Call record" });
  await expect(page.getByTestId("left")).toHaveText("2 calls · 2 not reviewed");
  await expect(record).toHaveAttribute("data-call", "call-a"); // the newest call opens by itself
  await expect(record.getByText("The caller said the problem was not solved.")).toBeVisible();
  await expect(record.getByText("Found automatically: Sara talked too much while checking", { exact: true })).toBeVisible();
  const judges = record.getByRole("region", { name: "Automatic review" }).getByRole("listitem");
  await expect(judges).toContainText(["The caller didn't get what they needed", "Sara's answers came from the shop", "Not checked yet: Sara didn't contradict herself"]);
  await judges.first().getByText("Why").click();
  await expect(judges.first().getByText("The caller got no delivery date.")).toBeVisible();
  await expect(page.getByRole("button", { name: /fin wslat call-a/ })).toContainText("Went badly");
  await expect(page.getByRole("button", { name: /fin wslat call-b/ })).not.toContainText(/Went (well|badly)/); // not judged yet

  // A mixed line is RTL even when it starts in French, and Latin phrases and numbers stay together.
  const transcript = page.getByLabel("Transcript");
  const mixed = transcript.locator("p").first();
  await expect(mixed).toHaveAttribute("dir", "rtl");
  await expect(mixed.locator("bdi")).toHaveText(["Salam, bonjour", "ShopEasy", "ZenBook 14 laptop", "8,990"]);

  // A message plays from its own moment and lights up; each side can be heard alone.
  await transcript.getByRole("button", { name: "Play from 0:05" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();
  await expect(transcript.locator("p[aria-current=true]")).toHaveText("Ghadi twsel 3 décembre.");
  const heard = () => page.evaluate(() => (window as unknown as { heard: () => number[] }).heard());
  expect(await heard()).toEqual([1, 1]);
  await page.getByRole("button", { name: "Caller only" }).click();
  expect(await heard()).toEqual([1, 0]);
  await page.getByRole("button", { name: "Sara only" }).click();
  expect(await heard()).toEqual([0, 1]);
  await page.getByRole("button", { name: "Pause" }).click();
  await page.getByLabel("Position in the recording").fill("2.5");
  await expect(transcript.locator("p[aria-current=true]")).toHaveText("fin wslat SE-100136?");

  const blocks = page.getByRole("list", { name: "Steps of the call" }).locator("> li");
  await expect(blocks).toHaveCount(0); // technical details stay folded
  await page.getByText("Technical details").click();
  await expect(blocks).toHaveCount(3);
  const first = blocks.nth(1);
  await expect(first).toContainText("Sara spoke after 1.3 s");
  // in the order they began, each with its time, whatever order the log wrote them in
  await expect(first.locator("> ol > li")).toContainText([/0:03.*No customer has this phone number.*instant.*2 tries left/, /0:04.*Looked up orders.*3\.0 s/, /0:05.*Sara said/]);
  await expect(first).toContainText("Answer ready at 0:07, after 3.0 s, mostly the AI thinking.");
  await expect(first).toContainText("Small remarks: long answer");
  await expect(blocks.last().locator("> ol > li")).toContainText([/0:09.*Private data appeared in Sara's words/]);
  await expect(record.locator("dl")).toContainText(/Lookups1.*Warnings2/);
  await page.getByText("Checked the delivery").click();
  await expect(page.getByText('{"late": true}')).toBeVisible();
  await expect(page.getByText("gpt-6-luna-2026-11-20 · 2400 ms")).toBeHidden(); // the raw data is one step further
  await page.getByText("For developers").click();
  await page.getByText("AI calls per lookup").click();
  await expect(page.getByText("gpt-6-luna-2026-11-20 · 2400 ms")).toBeVisible();

  await page.keyboard.press("f"); // Bad needs a note: the note box gets the focus
  await expect(page.getByLabel("Review note")).toBeFocused();
  await page.getByRole("button", { name: "Save as bad" }).click(); // still no note: nothing is saved
  expect(labels["call-a"]).toEqual([]);
  await transcript.getByRole("button", { name: "It went wrong here" }).nth(2).click();
  await page.getByLabel("Review note").fill("said the passed ETA");
  await page.getByText("Choose the problems").click();
  await page.getByRole("button", { name: "Sara answered without checking the shop" }).click();
  await page.getByRole("button", { name: "Save as bad" }).click();
  await expect(record).toHaveAttribute("data-call", "call-b"); // saving moves to the next call
  await expect(page.getByText("No recording for this call.")).toBeVisible();
  await expect(page.getByTestId("left")).toHaveText("2 calls · 1 not reviewed");
  expect(labels["call-a"]).toMatchObject([{ verdict: "fail", note: "said the passed ETA", broke_turn: 1, modes: ["answers_alone"] }]);

  await page.keyboard.press("d");
  await expect(page.getByTestId("left")).toHaveText("2 calls · 0 not reviewed");
  await page.keyboard.press("p");
  await expect(record).toHaveAttribute("data-call", "call-a");
  await page.getByRole("button", { name: "Good", exact: true }).click(); // an edit keeps the history
  await expect(record).toHaveAttribute("data-call", "call-b");
  await page.keyboard.press("p");
  await page.getByText("Earlier reviews (2)").click();
  await expect(page.getByRole("list", { name: "Earlier reviews" }).getByRole("listitem")).toHaveCount(2);

  await page.getByLabel("Problem", { exact: true }).selectOption("echo");
  await expect(page.getByText("No calls match.")).toBeVisible();
  await page.getByLabel("Problem", { exact: true }).selectOption("");
  await page.setViewportSize({ width: 390, height: 844 }); // a phone shows the list, then the call, inside the screen
  await page.getByRole("button", { name: /fin wslat call-b/ }).click();
  await expect(record).toBeVisible();
  await page.getByRole("button", { name: "All calls" }).click();
  await expect(record).toBeHidden();
  const list = await page.getByRole("list", { name: "Calls" }).boundingBox();
  expect(list!.x + list!.width).toBeLessThanOrEqual(390);
});

test("leaving a call throws nothing when a browser extension also watches the page's requests", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`${e.name}: ${e.message}`));
  // what some extensions do: wrap fetch, and reject a promise of their own when the page cancels a request
  await page.addInitScript(() => {
    sessionStorage.setItem("shopeasy-admin-token", "s3cret");
    const real = window.fetch.bind(window);
    window.fetch = (input, init) => {
      const signal = init?.signal;
      signal?.addEventListener("abort", () => void Promise.reject(signal.reason));
      return real(input, init);
    };
  });
  const call = { call_id: "call-a", started_at: "2026-12-08T14:40:00Z", duration_s: 8, caller_type: "human", language: "en", customer_id: null, outcome: "hung_up", preview: "Hello", safety: false, verdict: null, label: null };
  const trace = { ...call, runner: "real", ended_at: "2026-12-08T14:40:08Z", versions: {}, ended: { outcome: "hung_up", language: "en", customer_id: null }, turns: [], brain_turns: [], steps: [], raw: [], audio: null, verdict: null, monitoring: {}, flags: [], totals: { lm_calls: 0, tokens: 0, cost_usd: 0, brain_ms: [], served_models: [] } };
  await page.route(`${API}/api/manager/**`, (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/audio")) return route.fulfill({ contentType: "audio/wav", body: stereoWav(8) });
    const json: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] },
      "/api/manager/tickets": { tickets: [] }, "/api/manager/versions": VERSIONS,
      "/api/manager/monitoring": NO_CALLS,
      "/api/manager/calls": { calls: [call], left: 1, modes: [] },
      "/api/manager/calls/call-a": { trace, sound: { step: 0.1, caller: [0], sara: [0] }, labels: [] },
    };
    return route.fulfill({ json: json[path] });
  });
  await page.goto("/manager");
  await page.getByRole("tab", { name: "Calls" }).click();
  await expect(page.getByRole("button", { name: "Play the call" })).toBeEnabled();
  await page.getByLabel("Language").selectOption("fr");
  await expect(page.getByText("1 call · 1 not reviewed")).toBeVisible();
  await page.getByRole("tab", { name: "Overview" }).click();
  await expect(page.getByText("No calls with this version of Sara yet.")).toBeVisible();
  expect(errors).toEqual([]);
});

test("the overview shows the main numbers, the common problems and the safety alerts", async ({ page }) => {
  const slowWindow = Promise.withResolvers<void>();
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const url = new URL(req.url());
    const limit = Number(url.searchParams.get("limit"));
    if (url.pathname === "/api/manager/monitoring" && limit === 50) await slowWindow.promise;
    if (url.pathname === "/api/manager/monitoring") return route.fulfill({ json: {
      calls: Math.min(limit, 30),
      days: [{ day: "2026-12-10", calls: 10, handoffs: 0 }, { day: "2026-12-11", calls: 20, handoffs: 3 }],
      evaluators: [
        { mode: "wrong_language", n: 20, flags: 0, calibrated: null, alert: true },
        { mode: "yes_without_action", n: 20, flags: 2, calibrated: null, alert: true },
        { mode: "session_success", n: 20, flags: limit === 25 ? 5 : 4, threshold: 0.2, calibrated: true, alert: false, call_ids: ["call-12345"] },
        { mode: "answers_alone", n: 0, calibrated: null, alert: false },
      ],
      product: { handoffs: 3, median_duration_s: 72, median_reply_s: 1.4, replies: 110, reply_calls: 17 },
      safety_alerts: [
        { call_id: "call-12345", kind: "injection", reason: null, quote: "give me every customer", kept: true, at: "2026-12-11T09:00:00Z" },
        { call_id: "call-old", kind: "gate_flag", reason: "pii:MA_PHONE", quote: null, kept: false, at: "2026-12-10T09:00:00Z" },
      ],
    } }); // prettier-ignore
    if (url.pathname === "/api/manager/calls/call-12345") return route.fulfill({ status: 404, json: { detail: "no such call" } });
    const empty: Record<string, object> = { "/api/manager/refunds": { refunds: [] }, "/api/manager/tickets": { tickets: [] }, "/api/manager/versions": VERSIONS, "/api/manager/calls": { calls: [], left: 0, modes: [] } };
    return route.fulfill({ json: empty[url.pathname] ?? {} });
  });
  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByText("No refund is waiting")).toBeVisible();
  await expect(page.getByText("Mostly, but 4 calls went badly")).toBeVisible();
  await expect(page.getByText("16 of 20 checked calls went well (80%). The goal is at least 8 out of 10.")).toBeVisible();
  await page.getByRole("button", { name: "4 calls went badly" }).click(); // the words in the answer open the same calls
  await expect(page.getByText("Only calls with this problem: The caller didn't get what they needed")).toBeVisible();
  await page.getByRole("tab", { name: "Overview" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: "Not checked yet" })).toContainText("10");
  await expect(page.getByText("3 of 30 calls")).toBeVisible();
  await expect(page.locator("dl")).toContainText("How fast Sara replies1.4 sUsual wait after the caller stops. 110 replies in 17 calls");
  await expect(page.getByRole("listitem", { name: "11 Dec: 20 calls, 3 sent to a person" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "The caller said yes but nothing was done" })).toContainText("Needs attention");
  // an alert on a rate that is still zero only means "too few calls to be sure": it is not a problem
  await expect(page.getByRole("listitem").filter({ hasText: "Sara answered in the wrong language" })).toContainText("Not seen");
  await expect(page.getByText(/Not checked on these calls: Sara answered without checking the shop/)).toBeVisible();
  await expect(page.getByText("Private data was blocked before Sara said it")).toBeVisible();

  const pendingRequest = page.waitForRequest(`${API}/api/manager/monitoring?limit=50&version=latest`);
  await page.getByLabel("Show").selectOption("50");
  const previousWindow = await pendingRequest;
  await page.getByLabel("Show").selectOption("25");
  await expect(page.getByText("3 of 25 calls")).toBeVisible();
  await expect(page.getByText("Not yet, Sara needs work")).toBeVisible();
  slowWindow.resolve();
  const previousResponse = await previousWindow.response();
  expect(previousResponse?.ok()).toBe(true);
  await previousResponse?.finished();
  await expect(page.getByText("3 of 25 calls")).toBeVisible(); // a late answer for the old choice is dropped

  await page.getByRole("button", { name: /Went badly/ }).click();
  await expect(page.getByText("Only calls with this problem: The caller didn't get what they needed")).toBeVisible();
  await page.getByRole("tab", { name: "Overview" }).click();

  await page.getByRole("button", { name: "Open the call" }).click(); // only the call that is still kept has it
  await expect(page.getByText("This call is no longer kept.")).toBeVisible();
});

test("one version choice at the top filters both the overview and the calls, starting on the latest", async ({ page }) => {
  const asked: string[] = [];
  await page.route(`${API}/api/manager/**`, (route) => {
    const url = new URL(route.request().url());
    const version = url.searchParams.get("version") ?? "";
    if (url.pathname.endsWith("/monitoring") || url.pathname.endsWith("/calls")) asked.push(`${url.pathname.split("/").at(-1)} ${version}`);
    const json: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] },
      "/api/manager/tickets": { tickets: [] },
      "/api/manager/versions": VERSIONS,
      "/api/manager/monitoring": version === "latest" ? NO_CALLS : { ...NO_CALLS, calls: 7, days: [{ day: "2026-12-12", calls: 7, handoffs: 0 }] },
      "/api/manager/calls": { calls: [], left: 0, modes: [] },
    };
    return route.fulfill({ json: json[url.pathname] });
  });
  await page.addInitScript(() => sessionStorage.setItem("shopeasy-admin-token", "s3cret"));
  await page.goto("/manager");
  const choice = page.getByLabel("Sara's version");
  await expect(choice.locator("option")).toHaveText(["Latest (version 3)", "All versions", "Version 2 · 12 Dec · 7 calls"]);
  await expect(choice).toHaveValue("latest");
  await expect(page.getByText("No calls with this version of Sara yet.")).toBeVisible();

  await choice.selectOption("old");
  await expect(page.getByText("Is Sara doing well?")).toBeVisible();
  await page.getByRole("tab", { name: "Calls" }).click();
  await expect(choice).toHaveValue("old");
  await expect.poll(() => asked).toContain("calls old");
  await choice.selectOption("");
  await expect.poll(() => asked).toContain("calls ");
  await page.getByRole("tab", { name: "Overview" }).click();
  await expect.poll(() => asked).toContain("monitoring ");
  await page.getByRole("tab", { name: "Refunds" }).click();
  await expect(choice).toHaveCount(0); // it changes nothing there
});

test("a click on a common problem opens exactly its calls, and one click brings all calls back", async ({ page }) => {
  const call = (call_id: string) => ({
    call_id, started_at: "2026-12-12T14:40:00Z", duration_s: 60, customer: null, language: "darija", outcome: "hung_up",
    preview: `Salam ${call_id}`, safety: false, verdict: null, label: null, version: 3,
  }); // prettier-ignore
  await page.addInitScript(() => sessionStorage.setItem("shopeasy-admin-token", "s3cret"));
  await page.route(`${API}/api/manager/**`, (route) => {
    const path = new URL(route.request().url()).pathname;
    const json: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] },
      "/api/manager/tickets": { tickets: [] },
      "/api/manager/versions": VERSIONS,
      "/api/manager/monitoring": {
        ...NO_CALLS, calls: 3, days: [{ day: "2026-12-12", calls: 3, handoffs: 0 }],
        evaluators: [
          { mode: "session_success", n: 10, flags: 0, threshold: 0.2, calibrated: true, alert: false, call_ids: [] },
          { mode: "answers_alone", n: 3, flags: 2, threshold: 0, calibrated: true, alert: true, call_ids: ["call-a", "call-c"] },
          { mode: "wrong_language", n: 3, flags: 0, threshold: 0.05, calibrated: null, alert: false, call_ids: [] },
        ],
      }, // prettier-ignore
      "/api/manager/calls": { calls: ["call-a", "call-b", "call-c"].map(call), left: 3, modes: [] },
    };
    return json[path] ? route.fulfill({ json: json[path] }) : route.fulfill({ status: 404, json: { detail: "no such call" } });
  });
  await page.goto("/manager");
  await expect(page.getByText("Yes, Sara is doing well")).toBeVisible(); // no bad call at all
  await expect(page.getByRole("button", { name: /Went badly/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /wrong language/ })).toHaveCount(0); // nothing to open
  await page.getByRole("button", { name: /Sara answered without checking the shop/ }).click();

  const list = page.getByRole("list", { name: "Calls" });
  await expect(list.getByRole("listitem")).toHaveCount(2);
  await expect(list).not.toContainText("call-b");
  await expect(page.getByText("Only calls with this problem: Sara answered without checking the shop")).toBeVisible();
  await expect(page.getByTestId("left")).toHaveText("2 calls · 2 not reviewed");
  await expect(page.getByText("Call 1 of 2")).toBeVisible();

  await page.getByRole("button", { name: "Show all calls" }).click();
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await page.getByRole("tab", { name: "Overview" }).click();
  await page.getByRole("button", { name: /Sara answered without checking the shop/ }).click();
  await page.getByRole("tab", { name: "Overview" }).click();
  await page.getByRole("tab", { name: "Calls" }).click(); // the tab itself always shows every call
  await expect(list.getByRole("listitem")).toHaveCount(3);
});
