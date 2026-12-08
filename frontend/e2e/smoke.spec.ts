import { expect, test, type Page } from "@playwright/test";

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
  await page.routeWebSocket(`${API.replace("http", "ws")}/live`, (ws) => {
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara", partial: true }));
    ws.send(JSON.stringify({ type: "output_transcript", text: "Salam, m3ak Sara mn ShopEasy.", partial: false }));
    ws.send(JSON.stringify({ type: "turn_complete" }));
    ws.onMessage((raw) => {
      const msg = JSON.parse(String(raw));
      fromBrowser.push(msg);
      if (msg.type !== "text") return;
      ws.send(JSON.stringify({ type: "function_call", function_call: { name: "ask_brain" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "brain_step", data: { step: "supervisor" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "brain_step", data: { step: "orders" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "tool_call", data: { tool: "ask_brain", ms: 812, status: "answered" } }));
      ws.send(JSON.stringify({ type: "call_event", kind: "gate_flag", data: { kind: "pii", hard: true } }));
      ws.send(JSON.stringify({ type: "function_response", function_response: { name: "ask_brain" } }));
      ws.send(JSON.stringify({ type: "output_transcript", text: "Commande dyalek tsiftat.", partial: false }));
      ws.send(JSON.stringify({ type: "turn_complete" }));
    });
  });

  await page.goto("/call");
  await expect(page.getByText("Yasmine Alaoui")).toBeVisible();
  await page.getByText("Yasmine Alaoui").click();
  await expect(page.getByText("Refund approved")).toBeVisible();

  await page.getByRole("button", { name: "Call ShopEasy" }).click();
  await expect(page.getByText("Salam, m3ak Sara mn ShopEasy.")).toBeVisible();
  // The fake mic beeps: the "…" bubble shows while the caller makes sound (Live sends words only at the end).
  await expect(page.getByRole("status", { name: "You are speaking" })).toBeVisible();

  await page.getByLabel("Message to Sara").fill("fin wslat commande dyali?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("fin wslat commande dyali?")).toBeVisible();
  await expect(page.getByText("Commande dyalek tsiftat.")).toBeVisible();
  await expect(page.getByTestId("brain-step")).toHaveText("Orders specialist");
  await expect(page.getByText("812 ms")).toBeVisible();
  await expect(page.getByText("gate flag")).toBeVisible();

  // The fake microphone streams 16 kHz PCM chunks through the worklet.
  await expect.poll(() => fromBrowser.filter((m) => m.type === "audio").length).toBeGreaterThan(0);

  await page.getByRole("button", { name: "End call" }).click();
  await expect(page.getByText("You ended the call.")).toBeVisible();
  await expect.poll(() => fromBrowser.some((m) => m.type === "close")).toBe(true);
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

test("the manager logs in and approves a refund", async ({ page }) => {
  let refunds = [
    { refund_id: "RF-1A2B3C4D", order_id: "SE-100012", customer_id: "C003", amount_dh: 450, method: "card", account: null, reason: "cancelled order", status: "pending_approval", created_on: "2026-12-01" },
  ];
  const auth: string[] = [];
  await page.route(`${API}/api/manager/**`, async (route) => {
    const req = route.request();
    auth.push(req.headers()["authorization"] ?? "");
    if (req.headers()["authorization"] !== "Bearer s3cret") return route.fulfill({ status: 401, json: { detail: "admin token required" } });
    const path = new URL(req.url()).pathname;
    if (path.endsWith("/decision")) {
      expect(req.postDataJSON()).toEqual({ approve: true });
      refunds = [];
      return route.fulfill({ json: { refund: { refund_id: "RF-1A2B3C4D", status: "paid" } } });
    }
    const body: Record<string, object> = {
      "/api/manager/refunds": { refunds },
      "/api/manager/tickets": { tickets: [] },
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
  await expect(page.getByText("Nothing waiting.")).toBeVisible();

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
