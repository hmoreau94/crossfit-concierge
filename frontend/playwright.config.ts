import { defineConfig, devices } from "@playwright/test";

// Smoke tests run against QA mode (fixtures, fixed clock, throwaway logins). See docs/QA.md.
// Needs the built PWA in ../web (npm run build) and the Python package installed (pip install -e ".[dev]").
const PORT = 8100;
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    ...devices["iPhone 14"],
    browserName: "chromium", // iPhone preset defaults to WebKit; Chromium is enough to catch inert/hit-target bugs
    timezoneId: "Europe/Paris", // the gym's; CI runs in UTC
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: {
    command: `${process.env.E2E_PYTHON ?? "python"} -m concierge.qa --port ${PORT}`,
    cwd: "..",
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
