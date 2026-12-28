import { defineConfig, devices } from "@playwright/test"

/**
 * End-to-end tests of the built app against a real server: `pnpm build && pnpm test:e2e`.
 * See docs/TESTING.md.
 */
// E2E_RECORD=1 keeps a trace and a video of every test, passed or not, to replay it later.
const record = !!process.env.E2E_RECORD

export default defineConfig({
  testDir: "./e2e/specs",
  outputDir: "./test-results",
  // A file shares one server, so its tests run in order; files run beside each other.
  fullyParallel: false,
  workers: process.env.CI ? 2 : 3,
  retries: process.env.CI ? 1 : 0,
  forbidOnly: !!process.env.CI,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: process.env.CI
    ? [["github"], ["html", { open: "never" }]]
    : [["list"], ["html", { open: "never" }]],
  use: {
    ...devices["Desktop Chrome"],
    viewport: { width: 1400, height: 900 },
    locale: "en-US",
    trace: record ? "on" : "retain-on-failure",
    video: record ? "on" : "off",
    screenshot: "only-on-failure",
    actionTimeout: 15_000,
  },
})
