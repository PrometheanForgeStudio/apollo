/**
 * An outside agent (omp, Claude Code and the rest speak the same protocol) answering in the
 * chat. The agent is scripted (`fixtures/agent.py`), but what it does is real: it asks, writes
 * files and calls Apollo's tools over MCP.
 */
import { existsSync } from "node:fs"
import path from "node:path"

import { read } from "../support/game"
import { AGENT, PYTHON } from "../support/server"
import { approve, expect, send, test } from "../support/test"

test("an admin adds an agent by its command and picks it for a chat", async ({ page, apollo }) => {
  await apollo.script("hello", [{ say: "Hello from the agent." }])
  await page.goto("/settings/ai/")
  await page.getByRole("combobox").filter({ hasText: "Add provider" }).click()
  await page.getByRole("option", { name: "Other ACP agent" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Name").fill("My agent")
  await dialog.getByRole("textbox", { name: /Command/ }).fill(`"${PYTHON}" "${AGENT}" ${apollo.modelUrl}`)
  await dialog.getByRole("button", { name: "Add", exact: true }).click()
  await expect(page.getByRole("button", { name: "Test My agent" })).toBeVisible()

  await page.goto("/assistant/")
  await page.getByRole("combobox", { name: /^Model:/ }).click()
  await page.getByRole("option", { name: /My agent/ }).click()
  await send(page, "Say hello [[hello]]")
  await expect(page.getByRole("log")).toContainText("Hello from the agent.")
})

/** A chat that talks to the scripted agent, opened in the page. */
async function agentChat(page: import("@playwright/test").Page, apollo: import("../support/test").Apollo) {
  const provider = await apollo.agent()
  const chat = await apollo.post("/api/ai/conversations", { provider_id: provider, model: "default" })
  await page.goto(`/assistant/?chat=${chat.id}`)
  // Until the chat has loaded, what is sent goes to the default model.
  await expect(page.getByRole("combobox", { name: "Model: default" })).toBeVisible()
}

for (const [button, written] of [["Approve", true], ["Deny", false]] as const) {
  test(`the agent writes a file only if asked and answered ${button}`, async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const key = `write-${button}`
    await apollo.script(key, [{ write: "notes/from-agent.txt", text: "made by the agent" }])
    await agentChat(page, apollo)
    await send(page, `Write a note [[${key}]]`)
    const log = page.getByRole("log")
    await expect(log.getByText("Needs approval")).toBeVisible()
    await log.getByRole("button", { name: button, exact: true }).click()
    await expect(log).toContainText(written ? "Wrote notes/from-agent.txt." : "Left notes/from-agent.txt alone.")
    expect(existsSync(path.join(game.folder, "notes/from-agent.txt"))).toBe(written)
  })
}

test("the agent's question is answered in the chat", async ({ page, apollo }) => {
  await apollo.script("agent-asks", [{ ask: "Which door?", options: ["Stone door", "Iron door"] }])
  await agentChat(page, apollo)
  await send(page, "Build a door [[agent-asks]]")
  await expect(page.getByText("Which door?").first()).toBeVisible()
  await page.getByRole("radio", { name: "Iron door" }).check()
  await page.getByRole("button", { name: "Answer" }).click()
  await expect(page.getByRole("log")).toContainText("You answered: Iron door")
})

test("the agent reads and plans through Apollo, and running code still asks", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await apollo.script("agent-tools", [
    { tool: "game_overview" },
    { tool: "plan_task", args: { title: "Add a door", criteria: ["The door opens"], priority: "high", depends_on: [] } },
    { tool: "start_game", args: { kind: "game" } },
    { tool: "stop_game" },
    { say: "Planned the door and ran the game." },
  ])
  await agentChat(page, apollo)
  await send(page, "Plan a door [[agent-tools]]")
  // Reading and planning need no card for an outside agent; running the game does.
  await approve(page, "start_game")
  const log = page.getByRole("log")
  await expect(log).toContainText("Planned the door and ran the game.")
  await expect(log).toContainText("game_overview: ok")
  await expect(log).toContainText("start_game: ok")
  expect(JSON.parse(read(game, "apollo/tasks.json")).tasks[0].title).toBe("Add a door")
})
