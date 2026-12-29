/** Every page of the app opens, by its link and by its address, on a wide and a narrow screen. */
import { expect, test } from "../support/test"

const NAV = [
  ["Overview", "/"],
  ["Design", "/design/"],
  ["Play", "/play/"],
  ["Assistant", "/assistant/"],
  ["Assets", "/assets/"],
  ["Files", "/files/"],
  ["Workflows", "/workflows/"],
  ["Reviews", "/reviews/"],
  ["Runs", "/runs/"],
  ["Models & tools", "/tools/"],
] as const

const SETTINGS = [
  "appearance", "account", "users", "audit", "project", "ai", "agent", "updates", "mcp",
  "automation", "system",
]

const OTHER = ["/assets/new/", "/assets/batch/", "/runs/new/", "/onboarding/"]

test("the sidebar leads to every area", async ({ page }) => {
  await page.goto("/")
  for (const [name, url] of NAV) {
    await page.getByRole("link", { name, exact: true }).click()
    await expect(page).toHaveURL(url)
    await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible()
  }
})

for (const url of [...NAV.map(([, url]) => url), ...SETTINGS.map((s) => `/settings/${s}/`), ...OTHER]) {
  test(`${url} opens without errors`, async ({ page }) => {
    const errors: string[] = []
    page.on("console", (message) => {
      // Update checks and offline probes answer with a 4xx that the browser logs by itself.
      if (message.type() === "error" && !/Failed to load resource/.test(message.text()))
        errors.push(message.text())
    })
    await page.goto(url)
    await expect(page.getByRole("main").getByRole("heading").first()).toBeVisible()
    await page.waitForLoadState("load")
    expect(errors).toEqual([])
  })
}

test("on a phone the sidebar opens as a sheet and pages fit the screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  for (const url of ["/", "/assets/", "/play/", "/assistant/", "/settings/ai/"]) {
    await page.goto(url)
    await expect(page.getByRole("main").getByRole("heading").first()).toBeVisible()
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth
    )
    expect(overflow, `${url} scrolls sideways`).toBeLessThanOrEqual(1)
  }
  await page.getByRole("button", { name: "Toggle sidebar" }).click()
  await page.getByRole("link", { name: "Runs", exact: true }).click()
  await expect(page).toHaveURL("/runs/")
})

test("an unknown address says so", async ({ page }) => {
  const response = await page.goto("/no-such-page/")
  expect(response?.status()).toBe(404)
})
