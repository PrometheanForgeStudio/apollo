/** A game is a folder: making one, opening one, and the brief, design and tasks kept with it. */
import { existsSync, mkdirSync } from "node:fs"
import path from "node:path"

import { read } from "../support/game"
import { expect, test } from "../support/test"

for (const [engine, label, file] of [
  ["godot", "Godot", "project.godot"],
  ["threejs", "three.js", "package.json"],
  ["unreal", "Unreal (C++)", ".uproject"],
] as const) {
  test(`a new ${label} game is made from the settings page`, async ({ page, apollo }) => {
    const name = `New${engine}`
    await page.goto("/settings/project/")
    await page.getByRole("combobox", { name: "Engine" }).selectOption({ label })
    await page.getByRole("textbox", { name: "New game" }).fill(name)
    await page.getByRole("button", { name: "Create in folder…" }).click()
    const dialog = page.getByRole("dialog")
    await dialog.getByRole("textbox", { name: "Folder path" }).fill(apollo.games)
    await dialog.getByRole("textbox", { name: "Folder path" }).press("Enter")
    await dialog.getByRole("button", { name: "Create here" }).click()
    await expect(page.getByRole("button", { name, exact: true })).toBeVisible()

    const folder = path.join(apollo.games, name)
    expect(existsSync(path.join(folder, file === ".uproject" ? `${name}.uproject` : file))).toBe(true)
    expect(existsSync(path.join(folder, "apollo/project.json"))).toBe(true)
    await page.goto("/")
    await expect(page.getByRole("link", { name: new RegExp(`^Engine ${label.split(" ")[0]}`) })).toBeVisible()
  })
}

test("an existing folder is opened and projects are switched", async ({ page, apollo }) => {
  const first = await apollo.newGame("Alpha")
  const folder = path.join(apollo.games, "Existing")
  mkdirSync(folder)

  await page.goto("/settings/project/")
  await page.getByRole("button", { name: "Open folder" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByRole("textbox", { name: "Folder path" }).fill(folder)
  await dialog.getByRole("textbox", { name: "Folder path" }).press("Enter")
  await dialog.getByRole("button", { name: /^Open/ }).click()
  await expect(page.getByRole("button", { name: "Existing", exact: true })).toBeVisible()
  expect(existsSync(path.join(folder, "apollo/assets"))).toBe(true)

  // The header's switcher goes back to the first one.
  await page.getByRole("button", { name: "Existing", exact: true }).click()
  await page.getByRole("menuitem", { name: /Alpha/ }).or(page.getByRole("option", { name: /Alpha/ })).click()
  await expect(page.getByRole("button", { name: "Alpha", exact: true })).toBeVisible()
  expect(existsSync(path.join(first.folder, "apollo"))).toBe(true)
})

test("the brief and the tasks are kept in the game's folder", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await page.goto("/")
  await page.getByRole("textbox", { name: "Game brief" }).fill("A tower defence in a dungeon.")
  await page.getByRole("button", { name: "Save", exact: true }).click()
  await expect(page.getByRole("button", { name: "Save", exact: true })).toBeDisabled()
  expect(read(game, "apollo/brief.md")).toContain("A tower defence in a dungeon.")

  for (const title of ["Lay the floor", "Place a trap"]) {
    await page.getByRole("textbox", { name: "New task" }).fill(title)
    await page.getByRole("button", { name: "Add", exact: true }).click()
    await expect(page.getByRole("combobox", { name: `Status of ${title}` })).toBeVisible()
  }

  await page.getByRole("combobox", { name: "What Place a trap waits for" }).selectOption({ label: "Lay the floor" })
  await expect(page.getByRole("button", { name: "Stop waiting for Lay the floor" })).toBeVisible()
  await page.getByRole("combobox", { name: "Who does Lay the floor" }).selectOption({ index: 1 })

  await page.getByRole("button", { name: "Add acceptance criteria" }).first().click()
  await page
    .getByRole("textbox", { name: "Acceptance criteria of Lay the floor" })
    .fill("The floor covers the room\nHeroes walk on it")
  await page.getByRole("button", { name: "Save", exact: true }).last().click()
  await expect(page.getByText("Heroes walk on it")).toBeVisible()

  await page.getByRole("combobox", { name: "Status of Lay the floor" }).selectOption("done")
  await page.reload()
  await expect(page.getByRole("combobox", { name: "Status of Lay the floor" })).toHaveValue("done")
  const tasks = JSON.parse(read(game, "apollo/tasks.json")).tasks
  expect(tasks.map((t: { title: string }) => t.title)).toEqual(["Lay the floor", "Place a trap"])
  expect(tasks[0].criteria).toEqual(["The floor covers the room", "Heroes walk on it"])

  await page.getByRole("button", { name: "Remove Place a trap" }).click()
  await expect(page.getByRole("combobox", { name: "Status of Place a trap" })).toHaveCount(0)
})

test("design pages are written, added and read back", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await page.goto("/design/")
  await page.getByRole("textbox", { name: "Text of core-loop" }).fill("Place traps, then watch.")
  await page.getByRole("button", { name: "Save page" }).click()
  await expect(page.getByText("Page saved")).toBeVisible()
  expect(read(game, "apollo/design/core-loop.md")).toContain("Place traps, then watch.")

  await page.getByRole("textbox", { name: "New page name" }).fill("heroes")
  await page.getByRole("button", { name: "Add page" }).click()
  await page.getByRole("textbox", { name: "Text of heroes" }).fill("Knights are slow.")
  await page.getByRole("button", { name: "Save page" }).click()
  await expect.poll(() => existsSync(path.join(game.folder, "apollo/design/heroes.md"))).toBe(true)

  await page.reload()
  await page.getByRole("combobox", { name: "Page" }).selectOption("core-loop")
  await expect(page.getByRole("textbox", { name: "Text of core-loop" })).toHaveValue(/Place traps/)

  // Its buttons hand the work to the agent, typed in but not sent.
  await page.getByRole("link", { name: "Plan tasks from the design" }).click()
  await expect(page).toHaveURL(/\/assistant\//)
  await expect(page.getByRole("textbox", { name: "Message" })).toHaveValue(/Turn the game design document into tasks/)
})

test("the folder path can't be typed before the first listing fills it", async ({ page }) => {
  let release = () => {}
  const held = new Promise<void>((resolve) => (release = resolve))
  await page.route(/\/api\/studio\/folders/, async (route) => {
    await held
    await route.continue()
  })
  await page.goto("/settings/project/")
  await page.getByRole("button", { name: "Open folder" }).click()
  const box = page.getByRole("dialog").getByRole("textbox", { name: "Folder path" })
  await expect(box).not.toBeEditable()
  release()
  await expect(box).toBeEditable()
  await expect(box).not.toHaveValue("")
})
