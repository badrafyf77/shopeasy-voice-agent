import { defineConfig, devices } from "@playwright/test";

const port = process.env.SHOPEASY_E2E_PORT ?? "8080";
const baseURL = `http://127.0.0.1:${port}`;

// Smoke tests against a mocked backend (REST via page.route, /live via page.routeWebSocket): free, no keys.
// Run `npm run build` first; the tests start the standalone production server (as in Docker).
export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL, trace: "retain-on-failure" },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        permissions: ["microphone"],
        launchOptions: {
          args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"],
        },
      },
    },
  ],
  webServer: { command: "npm run start", env: { HOSTNAME: "127.0.0.1", PORT: port }, url: `${baseURL}/call`, reuseExistingServer: !process.env.CI },
});
