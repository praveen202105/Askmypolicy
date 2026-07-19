import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";
const hostIp = process.env.PLAYWRIGHT_HOST_IP;
const requestedSlowMo = Number(process.env.PLAYWRIGHT_SLOW_MO ?? "0");
const slowMo = Number.isFinite(requestedSlowMo) && requestedSlowMo > 0 ? requestedSlowMo : 0;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  retries: 0,
  // The suite shares one development proxy/backend process. Serial browser
  // workers keep session-cookie integration checks deterministic.
  workers: 1,
  use: {
    baseURL,
    launchOptions: {
      ...(hostIp ? { args: [`--host-resolver-rules=MAP ${new URL(baseURL).hostname} ${hostIp}`] } : {}),
      ...(slowMo ? { slowMo } : {}),
    },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: process.env.PLAYWRIGHT_VIDEO === "1" ? "on" : "off",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
