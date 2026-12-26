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

test("a call shows the transcript, the brain's step and tool calls, and ends cleanly", async ({ page }) => {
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
      if (msg.type !== "text") return;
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

  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("Salam, m3ak Sara mn ShopEasy.")).toBeVisible();
  await page.getByLabel("Message to Sara").fill("fin wslat commande dyali?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("fin wslat commande dyali?")).toBeVisible();
  const working = page.getByTestId("sara-working");
  await expect(working).toContainText("كنراجع التفاصيل");
  await expect(working).toHaveAttribute("dir", "rtl");
  await expect(working.getByText("توصيل الطاجين")).toBeVisible();
  await expect(working.locator("p").first()).toHaveCSS("font-size", "20px");
  await expect(page.getByText("Agent brain")).toBeHidden();
  advance();
  await expect(working).toContainText("كنشوف الكوموند ديالك");
  answer();
  await expect(page.getByText("Commande dyalek tsiftat.")).toBeVisible();
  await expect(working).toHaveCount(0);
  await page.getByText("Call diagnostics").click();
  await expect(page.getByTestId("brain-step")).toHaveText("Orders specialist");
  await expect(page.getByText("812 ms")).toBeVisible();
  await expect(page.getByText("gate flag")).toBeVisible();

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
  await expect(page.getByRole("button", { name: "Call ShopEasy" })).toBeVisible();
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

test("the manager logs in, finishes a refund whose payment failed, and closes a ticket", async ({ page }) => {
  let refunds = [
    { refund_id: "RF-1A2B3C4D", order_id: "SE-100012", customer_id: "C003", amount_dh: 450, method: "card", account: null, reason: "cancelled order", status: "pending_approval", created_on: "2026-12-01" },
  ];
  let tickets = [
    { ticket_id: "TK-1A2B3C4D", call_id: "c1", customer_id: "C003", reason_code: "delivery_problem", summary: "EN: late parcel", status: "open", created_at: "2026-12-01T10:00:00" },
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
      "/api/manager/security-events": { events: [] },
      "/api/manager/evals": { brain: [{ run: "20261206-010302", model: "openai/gpt-6-luna", splits: "test", git: "a839dd1", cost: 0.008, n: 26, score: 0.868, hard_fails: 1, p50_s: 4.28, p95_s: 6.4 }], live: [] },
    };
    return route.fulfill({ json: body[path] });
  });

  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("wrong");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByLabel("Admin token")).toBeVisible(); // still on the login
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByText("RF-1A2B3C4D")).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("approved, not paid yet")).toBeVisible();
  await expect(page.getByRole("button", { name: "Reject" })).toHaveCount(0);
  await page.getByRole("button", { name: "Pay now" }).click();
  await expect(page.getByText("Nothing waiting.")).toBeVisible();

  await page.getByRole("tab", { name: "Tickets" }).click();
  await page.getByRole("button", { name: "Called back" }).click();
  await expect(page.getByText("No open tickets.")).toBeVisible();

  await page.getByRole("tab", { name: "Eval scores" }).click();
  await expect(page.getByText("0.868")).toBeVisible();
});

test("the recording page lists the L3 clips and a click fills the clip name", async ({ page }) => {
  await page.route(`${API}/api/dev/clips`, (r) =>
    r.fulfill({
      json: {
        clips: [
          { name: "order-darija-04-t0", text: "Ra9mi 0603216312.", noisy: true, recorded: true },
          { name: "order-darija-04-t1", text: "Ah, Nadia.", noisy: false, recorded: false },
        ],
      },
    }),
  );
  await page.goto("/dev/recording");
  await expect(page.getByText("L3 clips: 1 of 2 recorded")).toBeVisible();
  await expect(page.getByText("background noise")).toBeVisible();
  await page.getByRole("button", { name: /Ah, Nadia/ }).click();
  await expect(page.getByLabel("Clip name")).toHaveValue("order-darija-04-t1");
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

test("the manager reviews calls one at a time with Pass / Fail / Defer and hotkeys", async ({ page }) => {
  const summary = (call_id: string, label: object | null) => ({
    call_id, started_at: "2026-12-08T15:00:00+00:00", duration_s: 42.1, runner: "real", caller_type: "person", customer: "C012",
    language: "darija", outcome: "handoff", turns: 2, flags: 1, verdict: { solved: false }, audio: false, cost_usd: 0.0021, label,
  }); // prettier-ignore
  const labels: Record<string, object[]> = { "call-a": [], "call-b": [] };
  const trace = (call_id: string) => ({
    call_id, started_at: "2026-12-08T15:00:00+00:00", duration_s: 42.1, runner: "real", caller_type: "person", customer: "C012",
    versions: { sara: "a1b2c3d4e5f6", brain: "0f9e8d7c6b5a", live_model: "gemini-4-live" },
    ended: { outcome: "handoff", language: "darija", customer_id: "C012", ticket_id: "TK-1" },
    turns: [
      { turn: 0, role: "sara", text: "Salam, ana Sara.", at: "2026-12-08T15:00:01+00:00", repeated: false },
      { turn: 1, role: "customer", text: "fin wslat SE-100136?", at: "2026-12-08T15:00:05+00:00", repeated: false },
      { turn: 1, role: "sara", text: "Ghadi twsel 3 décembre.", at: "2026-12-08T15:00:09+00:00", repeated: false },
    ],
    steps: [{ turn: 1, state: "Delegate", kind: "tool_call", at: "2026-12-08T15:00:06+00:00", data: { tool: "ask_brain", ms: 3100 } }],
    brain_turns: [{
      turn: 1, request_en: "Where is order SE-100136?", route: [{ name: "ask_orders", args: { question: "where" } }], specialists: ["orders"],
      shop_calls: [{ specialist: "orders", tool: "track_delivery", args: { order_id: "SE-100136" }, ms: 12, error: null, output: "{\"late\": true}", retrieved: [] }],
      answer: { say: "Order SE-100136 is late.", facts: [], next_action: "none", proposal_id: null }, gate_flags: [],
      lm: [{ model: "openai/gpt-6-luna", served: "gpt-6-luna-2026-11-20", ms: 2400, tokens: 900, cost: 0.0021, error: null }],
      tokens: 900, cost_usd: 0.0021, ms: 3050,
    }],
    raw: [{ dir: "out", text: "Ghadi", partial: true, at: "2026-12-08T15:00:08.100+00:00" }],
    audio: null, verdict: { solved: false }, flags: [{ kind: "speech_without_text", hard: false, turn: 1 }],
    totals: { lm_calls: 1, tokens: 900, cost_usd: 0.0021, brain_ms: [3050], served_models: ["gpt-6-luna-2026-11-20"] },
  }); // prettier-ignore
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const path = new URL(req.url()).pathname;
    const id = path.split("/")[4];
    if (path.endsWith("/label")) {
      const label = { call_id: id, ...req.postDataJSON(), at: `2026-12-08T15:0${labels[id].length}:00` };
      labels[id].push(label);
      return route.fulfill({ json: { label, labels: labels[id] } });
    }
    if (path === "/api/manager/calls") {
      const calls = ["call-a", "call-b"].map((c) => summary(c, labels[c].at(-1) ?? null));
      return route.fulfill({ json: { calls, left: calls.filter((c) => !c.label).length, modes: ["answers_alone", "waiting_talk"] } });
    }
    if (id) return route.fulfill({ json: { trace: trace(id), labels: labels[id] } });
    const empty: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] }, "/api/manager/tickets": { tickets: [] },
      "/api/manager/security-events": { events: [] }, "/api/manager/evals": { brain: [], live: [] },
    }; // prettier-ignore
    return route.fulfill({ json: empty[path] });
  });
  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("tab", { name: "Review calls" }).click();

  await expect(page.getByTestId("left")).toHaveText("2 left");
  await expect(page.getByText("call-a", { exact: true })).toBeVisible();
  await expect(page.getByText("caller: not solved")).toBeVisible();
  await page.getByText(/Turn 1 · brain 3.0 s/).click(); // brain steps are collapsed until opened
  await expect(page.getByText("Order SE-100136 is late.")).toBeVisible();

  await page.keyboard.press("f"); // Fail needs a note: the note box gets the focus
  await expect(page.getByLabel("Review note")).toBeFocused();
  await page.getByRole("button", { name: "Save fail" }).click(); // still no note: nothing is saved
  expect(labels["call-a"]).toEqual([]);
  await page.getByLabel("Transcript").getByText("Ghadi twsel 3 décembre.").click();
  await page.getByLabel("State that broke").selectOption("Relay");
  await page.getByLabel("Review note").fill("said the passed ETA");
  await page.getByLabel("Failure modes in this call").getByRole("button", { name: "answers_alone" }).click();
  await page.getByRole("button", { name: "Save fail" }).click();
  await expect(page.getByText("call-b", { exact: true })).toBeVisible(); // saving moves to the next call
  await expect(page.getByTestId("left")).toHaveText("1 left");
  expect(labels["call-a"]).toMatchObject([{ verdict: "fail", note: "said the passed ETA", broke_turn: 1, broke_state: "Relay", modes: ["answers_alone"] }]);

  await page.keyboard.press("d");
  await expect(page.getByTestId("left")).toHaveText("0 left");
  await page.keyboard.press("p");
  await expect(page.getByText("call-a", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Pass" }).click(); // an edit keeps the history
  await expect(page.getByText("call-b", { exact: true })).toBeVisible(); // saved, moved on
  await page.keyboard.press("p");
  await expect(page.getByLabel("Label history").getByRole("listitem")).toHaveCount(2);
});

test("call monitoring shows coverage, threshold alerts and recent safety events", async ({ page }) => {
  const slowWindow = Promise.withResolvers<void>();
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const url = new URL(req.url());
    const limit = Number(url.searchParams.get("limit"));
    if (url.pathname === "/api/manager/monitoring" && limit === 50) await slowWindow.promise;
    if (url.pathname === "/api/manager/monitoring") return route.fulfill({ json: {
      calls: Math.min(limit, 30),
      evaluators: [
        { mode: "yes_without_action", n: 20, corrected: 0.1, low: 0, high: 0.25, threshold: 0, alert: true },
        { mode: "session_success", n: 0, threshold: 0.9, alert: false },
      ],
      product: { resolved: 8, handoffs: 2, callback_tickets: 2, repeat_calls: 0, median_duration_s: 72,
        median_first_reply_s: 4.1, caller_verdicts: { yes: 7, no: 3 } },
      safety_alerts: [{ call_id: "call-12345", kind: "injection", reason: null, at: "2026-12-11T09:00:00Z" }],
    } });
    const empty: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] }, "/api/manager/tickets": { tickets: [] },
      "/api/manager/security-events": { events: [] }, "/api/manager/evals": { brain: [], live: [] },
    };
    return route.fulfill({ json: empty[url.pathname] ?? {} });
  });
  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("tab", { name: "Call monitoring" }).click();
  await expect(page.getByText("30 completed calls in this window")).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "yes without action" })).toContainText("Over threshold");
  await expect(page.getByRole("row").filter({ hasText: "session success" })).toContainText("Awaiting scores");
  await expect(page.getByText("injection", { exact: true })).toBeVisible();
  const pendingRequest = page.waitForRequest(`${API}/api/manager/monitoring?limit=50`);
  await page.getByLabel("Window").selectOption("50");
  const previousWindow = await pendingRequest;
  await page.getByLabel("Window").selectOption("25");
  await expect(page.getByText("25 completed calls in this window")).toBeVisible();
  slowWindow.resolve();
  const previousResponse = await previousWindow.response();
  expect(previousResponse?.ok()).toBe(true);
  await previousResponse?.finished();
  await expect(page.getByText("25 completed calls in this window")).toBeVisible();
});

test("the manager corrects Claude's Darija draft in pass 1, and pass 2 stays closed for a week", async ({ page }) => {
  const posted: object[] = [];
  const items = [
    { id: "i01", source: "cli-d4df#2", stratum: "other", caller: "رقم التيفون ديالي هو the phone number on file.", sara: "Salam, bonjour, معكم سارة من ShopEasy، الطلب ديال ZenBook 14 laptop ب 8,990 درهم." },
    { id: "i02", source: "cc2fd7a0#10", stratum: "other", caller: "", sara: "واش بغيتي نساعدك" },
  ];
  const drafts = { i01: { id: "i01", wrong_language: false, darija_unnatural: true, reason: "masculine with a woman's name", rewrite: "واش معايا سلمى؟" } };
  await page.route(`${API}/api/manager/**`, (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    if (path === "/api/manager/agreement/1/1") return route.fulfill({ json: { items, labels: {}, drafts, criteria: ["wrong_language", "darija_unnatural"] } });
    if (path === "/api/manager/agreement/1/2") return route.fulfill({ status: 409, json: { detail: "pass 1 is not finished (1/2)" } });
    if (path.startsWith("/api/manager/agreement/1/1/")) {
      posted.push(req.postDataJSON());
      return route.fulfill({ json: { label: { id: path.split("/").at(-1), ...req.postDataJSON() }, done: posted.length } });
    }
    const empty: Record<string, object> = {
      "/api/manager/refunds": { refunds: [] }, "/api/manager/tickets": { tickets: [] }, "/api/manager/calls": { calls: [], left: 0, modes: [] },
      "/api/manager/security-events": { events: [] }, "/api/manager/evals": { brain: [], live: [] },
    }; // prettier-ignore
    return route.fulfill({ json: empty[path] ?? {} });
  });
  await page.goto("/manager");
  await page.getByLabel("Admin token").fill("s3cret");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("tab", { name: "Darija labels" }).click();

  await expect(page.getByTestId("darija-left")).toHaveText("2 left");
  await expect(page.getByLabel("Better Darija")).toHaveValue("واش معايا سلمى؟"); // the draft, ready to correct
  await expect(page.getByText("Claude's note: masculine with a woman's name")).toBeVisible();
  // A mixed line stays RTL even when it starts in French, and Latin phrases and numbers stay together.
  await expect(page.getByTestId("darija-sara")).toHaveAttribute("dir", "rtl");
  await expect(page.getByTestId("darija-sara").locator("bdi")).toHaveText(["Salam, bonjour", "ShopEasy", "ZenBook 14 laptop", "8,990"]);
  await expect(page.getByTestId("darija-caller").locator("bdi")).toHaveText(["the phone number on file"]);
  await page.screenshot({ path: "test-results/darija-panel.png", fullPage: true });
  await page.getByLabel("Better Darija").fill("واش معايا سلمى عافاك؟");
  await page.getByRole("group", { name: "wrong_language" }).getByRole("button", { name: "n/a" }).click();
  await page.getByRole("button", { name: "Save and next" }).click();
  await expect(page.getByTestId("darija-left")).toHaveText("1 left");
  expect(posted).toEqual([{ wrong_language: null, darija_unnatural: true, reason: "", rewrite: "واش معايا سلمى عافاك؟" }]);
  await expect(page.getByLabel("Better Darija")).toHaveValue(""); // i02 has no draft

  await page.getByRole("button", { name: "Pass 2" }).click();
  await expect(page.getByText("pass 1 is not finished (1/2)")).toBeVisible();
});
