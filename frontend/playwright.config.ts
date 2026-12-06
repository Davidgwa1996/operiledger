import { randomUUID } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

if (process.env.OPERILEDGER_TEST_HOST !== "test-db" || process.env.DJANGO_SETTINGS_MODULE !== "config.settings.test") {
  throw new Error("Run the browser service from compose.e2e.yaml against the isolated test database.");
}
process.env.OPERILEDGER_E2E_FIXTURE ??= join(tmpdir(), "operiledger-fixture-" + randomUUID());

export default defineConfig({
  testDir: "./e2e",
  outputDir: join(tmpdir(), "operiledger-browser-results"),
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  timeout: 60000,
  use: {
    baseURL: "http://127.0.0.1:8765",
    browserName: "chromium",
    actionTimeout: 15000,
    reducedMotion: "reduce",
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  webServer: {
    command: "python ../scripts/e2e_server.py",
    url: "http://127.0.0.1:8765/health/ready",
    reuseExistingServer: false,
    gracefulShutdown: { signal: "SIGTERM", timeout: 25000 },
    timeout: 90000,
  },
});
