/** Runs, the models and tools page, and the files browser. */
import { runsFinished, write } from "../support/game"
import { expect, test } from "../support/test"

test("a command is run from the Runs page and its log read", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.goto("/runs/new/")
  await page.getByRole("textbox", { name: "Search commands" }).fill("hardware")
  await expect(page.getByRole("button", { name: "asset list" })).toHaveCount(0)
  await page.getByRole("button", { name: "hardware" }).click()
  await page.getByRole("button", { name: /^(Run|Start)/ }).click()
  await runsFinished(apollo)
  await page.goto("/runs/")
  await page.getByRole("link", { name: /hardware/ }).click()
  await expect(page.getByText("completed").first()).toBeVisible()
  await expect(page.getByRole("main")).toContainText(/cpu/i)
})

test("models and tools says what runs here and what can be downloaded", async ({ page }) => {
  await page.goto("/tools/")
  const engines = page.getByRole("tabpanel", { name: "Engines" })
  await expect(engines).toContainText("Blender procedural props", { timeout: 60_000 })
  await expect(engines).toContainText("This machine")
  // A model with a licence limit stays off until a person approves it.
  await expect(engines).toContainText("off until you approve its licence warning")
  for (const tab of ["Downloads", "Apps"]) {
    await page.getByRole("tab", { name: tab }).click()
    await expect(page.getByRole("tabpanel", { name: tab })).not.toBeEmpty()
  }
})

test("the files browser shows the game's docs and nothing outside them", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  write(game, "docs/notes.md", "# Level notes\n\nThe exit is on the left.")
  write(game, "secret.txt", "not for the browser")
  await page.goto("/files/")
  await page.getByRole("link", { name: /^docs/ }).or(page.getByRole("button", { name: /^docs/ })).first().click()
  await page.getByText("notes.md").first().click()
  await expect(page.getByText("The exit is on the left.")).toBeVisible()
  for (const bad of ["docs/../secret.txt", "../secret.txt", "/etc/hosts"]) {
    const response = await page.request.get(`/api/studio/file?path=${encodeURIComponent(bad)}&project=${game.name}`)
    expect(response.ok(), bad).toBe(false)
  }
})
