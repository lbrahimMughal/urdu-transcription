import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests", timeout: 90000, workers: 1,
  use: { baseURL: "http://127.0.0.1:3000", channel: "chrome", headless: true, trace: "retain-on-failure" },
  webServer: { command: "pnpm dev", url: "http://127.0.0.1:3000", reuseExistingServer: true, timeout: 120000 },
});
