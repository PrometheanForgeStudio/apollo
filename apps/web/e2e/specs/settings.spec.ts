/** The settings a person changes while setting Apollo up for a game. */
import { expect, test } from "../support/test"

test("an AI provider is added, tested, made the default and removed", async ({ page, apollo }) => {
  await page.goto("/settings/ai/")
  await page.getByRole("combobox").filter({ hasText: "Add provider" }).click()
  await page.getByRole("option", { name: "OpenAI-compatible" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Name").fill("Second")
  await dialog.getByLabel("Base URL").fill(`${apollo.modelUrl}/v1`)
  await dialog.getByRole("textbox", { name: "API key (optional)" }).fill("sk-not-a-real-key")
  await dialog.getByRole("button", { name: "Add", exact: true }).click()
  await expect(page.getByRole("button", { name: "Test Second" })).toBeVisible()
  // A stored key never comes back to the browser.
  const listed = JSON.stringify(await apollo.get("/api/ai/providers"))
  expect(listed).not.toContain("sk-not-a-real-key")

  await page.getByRole("button", { name: "Test Second" }).click()
  await expect(page.getByText(/1 model|works|connected/i).first()).toBeVisible()

  await page.getByRole("button", { name: "Remove Second" }).click()
  await page.getByRole("alertdialog").or(page.getByRole("dialog")).getByRole("button", { name: /Remove|Delete/ }).click()
  await expect(page.getByRole("button", { name: "Test Second" })).toHaveCount(0)
})

test("the chosen colors are kept after a reload", async ({ page }) => {
  await page.goto("/settings/appearance/")
  // The page saves a moment after the click; a reload before that loses the choice.
  const saved = page.waitForResponse(
    (r) => r.url().includes("/api/settings/appearance") && r.request().method() === "PUT"
  )
  await page.getByRole("button", { name: "Dark", exact: true }).click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await saved
  await page.reload()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await page.getByRole("button", { name: "Light", exact: true }).click()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
})

test("instructions and a skill of one's own reach the agents", async ({ page, apollo }) => {
  await page.goto("/settings/agent/")
  await page.getByRole("textbox", { name: "Instructions" }).fill("Build everything out of slate.")
  await page.getByRole("button", { name: "Save", exact: true }).click()
  await expect(page.getByRole("button", { name: "Save", exact: true })).toBeDisabled()

  await page.getByRole("button", { name: "Add skill" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Name").fill("house-style")
  await dialog.getByLabel(/Description|When/).first().fill("How our assets look.")
  await dialog.getByLabel("Instructions").fill("Use slate.")
  await dialog.getByRole("button", { name: /^(Save|Add)/ }).click()
  await expect(page.getByRole("switch", { name: "Use house-style" })).toBeChecked()

  const project = await apollo.newGame()
  await apollo.script("skills", [
    { tool: "list_skills" },
    { tool: "read_skill", args: { name: "house-style" } },
    { say: "Read it." },
  ])
  await page.goto("/assistant/")
  await page.getByRole("textbox", { name: "Message" }).fill(`[[skills]] ${project.name}`)
  await page.getByRole("button", { name: "Send", exact: true }).click()
  await expect(page.getByRole("log")).toContainText("Read it.")
  const [first, , last] = await apollo.asked("skills")
  expect(first!.system).toContain("Build everything out of slate.")
  expect(last!.results[1]!.text).toContain("Use slate.")

  // Switched off, the agent no longer sees it.
  await page.goto("/settings/agent/")
  await page.getByRole("switch", { name: "Use house-style" }).click()
  await expect(page.getByRole("switch", { name: "Use house-style" })).not.toBeChecked()
  await apollo.script("skills-off", [{ tool: "list_skills" }, { say: "Looked." }])
  await page.goto("/assistant/")
  await page.getByRole("textbox", { name: "Message" }).fill("[[skills-off]]")
  await page.getByRole("button", { name: "Send", exact: true }).click()
  await expect(page.getByRole("log")).toContainText("Looked.")
  const asked = await apollo.asked("skills-off")
  expect(asked[1]!.results[0]!.text).toContain("design-game")
  expect(asked[1]!.results[0]!.text).not.toContain("house-style")
})

test("a scheduled trigger runs when asked and its answer is kept", async ({ page, apollo }) => {
  await apollo.script("nightly", [{ say: "All is well tonight." }])
  await page.goto("/settings/automation/")
  await page.getByRole("textbox", { name: "Name" }).fill("Nightly look")
  await page.getByRole("textbox", { name: "Prompt" }).fill("How is the game? [[nightly]]")
  await page.getByRole("button", { name: "Add trigger" }).click()
  await expect(page.getByText("Nightly look")).toBeVisible()
  await page.getByRole("button", { name: /Run now|Run Nightly look|^Run$/ }).click()
  await expect.poll(async () => (await apollo.asked("nightly")).length).toBeGreaterThan(0)
  await page.goto("/assistant/")
  await page.getByRole("complementary", { name: "Chats" }).getByRole("button").nth(1).click()
  await expect(page.getByRole("log")).toContainText("All is well tonight.")
})

test("what an admin does is written to the audit log", async ({ page, apollo }) => {
  await apollo.newGame("Audited")
  await page.goto("/settings/audit/")
  await expect(page.getByRole("main")).toContainText("studio.project.new")
  await expect(page.getByRole("main")).toContainText(/audited-/)
})

test("the terminal can be switched off for the whole server", async ({ page, apollo }) => {
  await page.goto("/settings/system/")
  const terminal = page.getByRole("switch", { name: "Terminal" })
  const was = await terminal.isChecked()
  await terminal.click()
  await expect(terminal).toBeChecked({ checked: !was })
  await page.reload()
  await expect(terminal).toBeChecked({ checked: !was })
  expect((await apollo.get("/api/settings/system")).terminal_enabled).toBe(!was)
  await terminal.click()
})
