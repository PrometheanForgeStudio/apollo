/** An outside program using Apollo over MCP with a token from the settings page. */
import type { Page } from "@playwright/test"

import { read } from "../support/game"
import { expect, test, type Apollo } from "../support/test"

async function newToken(page: Page, name: string, full: boolean) {
  await page.goto("/settings/mcp/")
  await page.getByRole("textbox", { name: "Token name" }).fill(name)
  if (full) await page.getByRole("checkbox", { name: "Full control" }).check()
  await page.getByRole("button", { name: "Create token" }).click()
  const shown = page.getByRole("textbox", { name: "Copy this token now. It isn't shown again." })
  await expect(shown).not.toHaveValue("")
  return shown.inputValue()
}

/** One JSON-RPC call, with only the token: no cookie, no CSRF header. */
async function rpc(apollo: Apollo, token: string, method: string, params: object = {}) {
  const response = await fetch(`${apollo.url}/api/mcp`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  })
  return { status: response.status, body: response.ok ? (await response.json()).result : null }
}

const names = async (apollo: Apollo, token: string): Promise<string[]> =>
  (await rpc(apollo, token, "tools/list")).body.tools.map((t: { name: string }) => t.name)

test("a read-only token reads the game and changes nothing", async ({ page, apollo }) => {
  const game = await apollo.newGame("Readable")
  const token = await newToken(page, "reader", false)
  const offered = await names(apollo, token)
  expect(offered).toContain("game_overview")
  expect(offered).not.toContain("write_design")
  expect(offered).not.toContain("start_game")

  const overview = await rpc(apollo, token, "tools/call", { name: "studio_project", arguments: {} })
  expect(overview.body.content[0].text).toContain(game.folder)
  const write = await rpc(apollo, token, "tools/call", {
    name: "write_design",
    arguments: { page: "story", text: "nope" },
  })
  expect(write.body?.isError ?? true).toBeTruthy()

  await page.goto("/settings/mcp/")
  await page.getByRole("button", { name: "Delete token reader" }).click()
  const confirm = page.getByRole("alertdialog").or(page.getByRole("dialog"))
  if (await confirm.count()) await confirm.getByRole("button", { name: /Revoke|Delete|Remove/ }).click()
  await expect.poll(async () => (await rpc(apollo, token, "tools/list")).status).toBe(401)
})

test("a full-control token designs and plans without a card", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  const token = await newToken(page, "builder", true)
  const offered = await names(apollo, token)
  // Full control also gets the app's own API, far more than the game tools.
  const reader = await names(apollo, await newToken(page, "reader-too", false))
  expect(offered.length).toBeGreaterThan(reader.length + 20)
  // Even so, a tool that runs code needs a person at the chat's Approve card.
  for (const name of ["start_game", "export_game", "run_editor_script", "install_packages"])
    expect(offered).not.toContain(name)

  for (const [name, args] of [
    ["write_design", { page: "story", text: "Written from outside." }],
    ["plan_task", { title: "Planned from outside", priority: "high", depends_on: [] }],
  ] as const) {
    const answer = await rpc(apollo, token, "tools/call", { name, arguments: args })
    expect(answer.body.isError, `${name}: ${answer.body.content[0].text}`).toBeFalsy()
  }
  expect(read(game, "apollo/design/story.md")).toContain("Written from outside.")
  expect(read(game, "apollo/tasks.json")).toContain("Planned from outside")
})
