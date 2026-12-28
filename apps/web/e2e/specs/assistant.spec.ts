/**
 * The assistant in the app, with a scripted model: what it may do, what it has to ask for,
 * and what the chat draws. Nothing here says how a real model behaves.
 */
import { existsSync } from "node:fs"
import path from "node:path"

import { read } from "../support/game"
import { approve, expect, send, test } from "../support/test"

test("a change waits for approval, and nothing happens on Deny", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await apollo.script("deny", [
    { tool: "write_design", args: { page: "story", text: "A secret story." } },
    { say: "Understood, nothing saved." },
  ])
  await page.goto("/assistant/")
  await send(page, "Write the story [[deny]]")
  const log = page.getByRole("log")
  await expect(log.getByText("Needs approval")).toBeVisible()
  expect(existsSync(path.join(game.folder, "apollo/design/story.md"))).toBe(false)
  await log.getByRole("button", { name: "Deny" }).click()
  await expect(log).toContainText("Understood, nothing saved.")
  expect(existsSync(path.join(game.folder, "apollo/design/story.md"))).toBe(false)
})

test("the assistant asks a question and gets the picked answer", async ({ page, apollo }) => {
  await apollo.script("question", [
    {
      tool: "ask_user_question",
      args: {
        questions: [
          {
            header: "Theme",
            question: "Which theme should the dungeon have?",
            options: [{ label: "Lava" }, { label: "Ice" }],
          },
        ],
      },
    },
    { say: "Noted." },
  ])
  await page.goto("/assistant/")
  await send(page, "Start [[question]]")
  await expect(page.getByText("Which theme should the dungeon have?")).toBeVisible()
  await page.getByRole("radio", { name: "Ice" }).check()
  await page.getByRole("button", { name: "Answer" }).click()
  await expect(page.getByRole("log")).toContainText("Noted.")
  const asked = await apollo.asked("question")
  expect(asked.at(-1)!.results[0]!.text).toContain("Ice")
})

test("show_ui draws numbers, a table and buttons that answer", async ({ page, apollo }) => {
  await apollo.script("ui", [
    {
      tool: "show_ui",
      args: {
        blocks: [
          { type: "stats", items: [{ label: "Trap kinds", value: 4 }] },
          { type: "table", title: "Traps", columns: ["Trap", "Cost"], rows: [["Spikes", 10]] },
          { type: "actions", items: [{ label: "Add a trap", message: "Add one more [[ui-again]]" }] },
        ],
      },
    },
    { say: "Here is the game so far." },
  ])
  await apollo.script("ui-again", [{ say: "Added to the list." }])
  await page.goto("/assistant/")
  await send(page, "Show the game [[ui]]")
  const log = page.getByRole("log")
  await expect(log).toContainText("Here is the game so far.")
  await expect(page.getByText("Trap kinds").first()).toBeVisible()
  await expect(page.getByRole("cell", { name: "Spikes" }).first()).toBeVisible()
  await page.getByRole("button", { name: "Add a trap" }).first().click()
  await expect(log).toContainText("Added to the list.")
})

test("a plan is shown while a longer task runs", async ({ page, apollo }) => {
  await apollo.script("plan-steps", [
    {
      tool: "write_plan",
      args: { items: [{ content: "Read the design", status: "completed" }, { content: "Build the door" }] },
    },
    { say: "Planned." },
  ])
  await page.goto("/assistant/")
  await send(page, "Plan it [[plan-steps]]")
  await expect(page.getByRole("log")).toContainText("Planned.")
  await expect(page.getByText("Build the door").first()).toBeVisible()
})

test("a specialist does a job, and its change still asks the person", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  const settings = await apollo.get("/api/settings/ai")
  await apollo.put("/api/settings/ai", { ...settings, delegation_enabled: true })
  try {
    await apollo.script("lead", [
      { tool: "delegate_task", args: { agent_name: "writer", task: "Write the story page [[writer]]" } },
      { say: "The writer saved the story." },
    ])
    await apollo.script("writer", [
      { tool: "write_design", args: { page: "story", text: "# Story\n\nThe heroes want the gold." } },
      { say: "Saved the story page." },
    ])
    await page.goto("/assistant/")
    await send(page, "Get the story written [[lead]]")
    await approve(page, "write_design")
    await expect(page.getByRole("log")).toContainText("The writer saved the story.")
    expect(read(game, "apollo/design/story.md")).toContain("The heroes want the gold.")
  } finally {
    await apollo.put("/api/settings/ai", settings)
  }
})

test("chats are kept, retried, rated and deleted", async ({ page, apollo }) => {
  await apollo.script("keep", [{ say: "A first answer." }])
  await page.goto("/assistant/")
  await send(page, "Remember me [[keep]]")
  const log = page.getByRole("log")
  await expect(log).toContainText("A first answer.")
  await page.reload()
  await page.getByRole("button", { name: "Remember me [[keep]]", exact: true }).click()
  await expect(log).toContainText("A first answer.")

  await apollo.script("keep", [{ say: "A second answer." }])
  await log.getByRole("button", { name: "Retry" }).click()
  await expect(log).toContainText("A second answer.")
  await expect(log).not.toContainText("A first answer.")
  await log.getByRole("button", { name: "Good response" }).click()

  const chats = page.getByRole("complementary", { name: "Chats" })
  await chats.getByRole("button", { name: "New chat" }).click()
  await expect(page.getByText("A second answer.")).toHaveCount(0)
  await chats.getByRole("button", { name: /^Delete “Remember me/ }).click()
  const confirm = page.getByRole("alertdialog").or(page.getByRole("dialog"))
  if (await confirm.count()) await confirm.getByRole("button", { name: "Delete" }).click()
  await expect(chats.getByRole("button", { name: /Remember me/ })).toHaveCount(0)
})

test("the side panel chats from any page", async ({ page, apollo }) => {
  await apollo.script("panel", [{ say: "Still on the same page." }])
  await page.goto("/runs/")
  await page.getByRole("button", { name: "Open the assistant panel" }).click()
  await send(page, "Are you there? [[panel]]")
  await expect(page.getByRole("log")).toContainText("Still on the same page.")
  await expect(page).toHaveURL("/runs/")
})
