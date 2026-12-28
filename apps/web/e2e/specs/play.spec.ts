/**
 * Running a game from the Play page: run, picture, pinned note, tests with their criteria,
 * export and playing the export. Godot is a stand-in (`fixtures/godot.py`): this checks what
 * Apollo does around the engine, not the engine.
 */
import { check, commit, finished, PRESET, PRESET_NAME, read, write } from "../support/game"
import { expect, test } from "../support/test"

test.skip(process.platform === "win32", "the stand-in Godot is a script")

const run = (page: import("@playwright/test").Page, name: string) =>
  page.getByRole("button", { name, exact: true }).click()

test("run the game, take a picture and pin a note that becomes a task", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await page.goto("/play/")
  await expect(page.getByRole("button", { name: "Screenshot" })).toBeDisabled()
  await run(page, "Run")
  await expect(page.getByLabel("Log")).toContainText("running")
  await run(page, "Screenshot")
  const picture = page.getByRole("img", { name: "Picture of the running game" })
  await expect(picture).toBeVisible()
  await expect.poll(() => picture.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(320)

  await page.getByRole("button", { name: "Pin a note on the picture" }).click({ position: { x: 40, y: 30 } })
  await page.getByRole("textbox", { name: "What is wrong here?" }).fill("The door is missing")
  await run(page, "Save note")
  await expect(page.getByRole("link", { name: "See the new task on the Overview" })).toBeVisible()
  await run(page, "Stop")
  await expect(page.getByText("Stopped")).toBeVisible()

  await page.getByRole("link", { name: "See the new task on the Overview" }).click()
  await expect(page.getByRole("combobox", { name: "Status of The door is missing" })).toBeVisible()
  const [task] = JSON.parse(read(game, "apollo/tasks.json")).tasks
  expect(task.notes[0].x).toBeLessThan(0.5)
  expect(task.notes[0].y).toBeLessThan(0.5)
})

test("tests that pass and a printed criterion that fails", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  await page.goto("/play/")
  await expect(page.getByRole("button", { name: "Run tests" })).toHaveCount(0)

  write(game, "tests/run_tests.gd", "extends SceneTree\n")
  commit(apollo, game, "tests")
  await page.reload()
  await run(page, "Run tests")
  await expect(page.getByText("Tests passed")).toBeVisible()
  await page.goto("/")
  await expect(page.getByText(/^Tests passed, /)).toBeVisible()

  write(game, "tests/checks.txt", check("The door opens", "fail"))
  await page.goto("/play/")
  await run(page, "Run tests")
  await expect(page.getByText(/^Tests failed/)).toBeVisible()
  await page.goto("/")
  await expect(page.getByText(/^Tests failed, /)).toBeVisible()
})

test("export the game, play the build and get a verdict", async ({ page, apollo }) => {
  const game = await apollo.newGame()
  write(game, "export_presets.cfg", PRESET)
  commit(apollo, game, "a preset")
  await page.goto("/play/")
  await expect(page.getByRole("combobox", { name: "Export preset" })).toHaveValue(PRESET_NAME)

  for (const [broken, verdict] of [[false, "Build passed"], [true, "Build failed"]] as const) {
    if (broken) {
      write(game, "broken", "")
      commit(apollo, game, "break the build")
    }
    await run(page, "Export")
    await expect(page.getByText("Exported", { exact: true })).toBeVisible()
    await expect(page.getByText("The build is at")).toBeVisible()
    expect((await finished(apollo)).run.exit_code).toBe(0)

    await run(page, "Play build")
    await expect(page.getByLabel("Log")).toContainText("playing the build")
    await run(page, "Stop")
    await expect(page.getByText(new RegExp(`^${verdict}`))).toBeVisible()
  }
  await page.goto("/")
  await expect(page.getByText(/^Build failed when played, /)).toBeVisible()
})

test("agents run the game unasked only after the person allows it", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.goto("/play/")
  const allow = page.getByRole("switch", { name: "Let agents run this game without asking" })
  await allow.click()
  await page.getByRole("alertdialog").or(page.getByRole("dialog")).getByRole("button", { name: "Allow" }).click()
  await expect(allow).toBeChecked()

  await apollo.script("unattended", [{ tool: "start_game", args: { kind: "game" } }, { tool: "stop_game" }, { say: "Ran it." }])
  await page.goto("/assistant/")
  await page.getByRole("textbox", { name: "Message" }).fill("Run it [[unattended]]")
  await page.getByRole("button", { name: "Send", exact: true }).click()
  await expect(page.getByRole("log")).toContainText("Ran it.")
  await expect(page.getByRole("log").getByText("Needs approval")).toHaveCount(0)

  await page.goto("/play/")
  await allow.click()
  await expect(allow).not.toBeChecked()
})
