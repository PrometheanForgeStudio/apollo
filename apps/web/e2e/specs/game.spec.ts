/**
 * A whole game in one go, as a person makes one in Apollo: new game, brief, design and tasks
 * with the assistant, assets through the pipeline and its review gates, code by an outside agent
 * on a task's branch, review and merge, playing, a note that becomes a fix, export and playing
 * the export.
 *
 * The agents are scripted and Godot is a stand-in, so this proves Apollo's side of every hand-over,
 * not that a model can make a game (`real-agent.spec.ts`) or that the game runs in Godot
 * (`real-godot.spec.ts`). Assets come from the real pipeline; the 3D one needs Blender.
 */
import { existsSync, readdirSync } from "node:fs"
import path from "node:path"
import type { Page } from "@playwright/test"

import { CRITERIA, TESTS, traps } from "../fixtures/traps"
import { check, finished, git, PRESET, read, runsFinished, commit, write } from "../support/game"
import { find } from "../support/server"
import { approve, expect, send, test, type AgentStep, type Apollo } from "../support/test"

const blender = find("blender", "APOLLO_BLENDER")

test.skip(process.platform === "win32", "the stand-in Godot is a script")

const click = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).click()
const dialog = (page: Page) => page.getByRole("alertdialog").or(page.getByRole("dialog"))

async function reply(page: Page, text: string) {
  await expect(page.getByRole("log")).toContainText(text, { timeout: 90_000 })
}

/** Opens a task's chat from the Overview, hands it to the outside agent and sends the request. */
async function buildTask(page: Page, apollo: Apollo, title: string, key: string, steps: (build: string) => AgentStep[]) {
  await page.goto("/")
  const row = page.getByRole("listitem").filter({ has: page.getByRole("combobox", { name: `Status of ${title}` }) })
  await row.getByRole("button", { name: "Build", exact: true }).click()
  await expect(page).toHaveURL(/\/assistant\/\?chat=/)
  const box = page.getByRole("textbox", { name: "Message" })
  await expect(box).toHaveValue(new RegExp(`Work on this task: ${title}`))
  const tasks = (await apollo.get("/api/studio/overview")).tasks as { title: string; build: string }[]
  const build = tasks.find((task) => task.title === title)!.build
  await apollo.script(key, steps(build))

  await page.getByRole("combobox", { name: /^Model:/ }).click()
  await page.getByRole("option", { name: /Scripted agent/ }).click()
  await box.fill(`${await box.inputValue()}\n\n[[${key}]]`)
  await click(page, "Send")
  return build
}

/** The agent asks before each file it writes and before it runs the game. */
async function allow(page: Page, ...what: string[]) {
  for (const item of what) await approve(page, item)
}

test("a game from an empty folder to a played export", async ({ page, apollo }) => {
  test.setTimeout(420_000)
  await apollo.agent()
  const game = { name: "", folder: path.join(apollo.games, "Keep") }
  const branchRuns = (build: string): AgentStep => ({ tool: "start_game", args: { kind: "tests", build } })

  await test.step("make the game", async () => {
    await page.goto("/settings/project/")
    await page.getByRole("textbox", { name: "New game" }).fill("Keep")
    await click(page, "Create in folder…")
    const folder = dialog(page).getByRole("textbox", { name: "Folder path" })
    await folder.fill(apollo.games)
    await folder.press("Enter")
    await click(page, "Create here")
    await expect(page.getByRole("button", { name: "Keep", exact: true })).toBeVisible()
    game.name = (await apollo.get("/api/studio/projects")).active
    expect(git(apollo, game, "log", "--oneline")).not.toBe("")
  })

  await test.step("write the brief", async () => {
    await page.goto("/")
    await page.getByRole("textbox", { name: "Game brief" }).fill("Defend a keep by placing traps.")
    await click(page, "Save")
    await expect(page.getByRole("button", { name: "Save", exact: true })).toBeDisabled()
  })

  await test.step("design it and plan it with the assistant", async () => {
    await apollo.script("design", [
      { tool: "game_overview" },
      { tool: "write_design", args: { page: "core-loop", text: "# Core loop\n\nPlace traps with gold." } },
      { tool: "plan_task", args: { title: "Place traps", detail: "From core-loop.", criteria: CRITERIA, priority: "high", depends_on: [] } },
      { say: "Designed and planned." },
    ])
    await page.goto("/design/")
    await page.getByRole("link", { name: "Design the game with the agent" }).click()
    const box = page.getByRole("textbox", { name: "Message" })
    await box.fill(`${await box.inputValue()} [[design]]`)
    await click(page, "Send")
    await allow(page, "write_design", "plan_task")
    await reply(page, "Designed and planned.")
    const [overview] = (await apollo.asked("design")).at(-1)!.results
    expect(overview).toBeDefined()
    expect(overview!.text).toContain("Defend a keep")
    expect(read(game, "apollo/design/core-loop.md")).toContain("Place traps with gold.")
  })

  await test.step("make a sound and put it in the game", async () => {
    await apollo.script("sound", [
      { tool: "create_asset", args: { name: "Coin", category: "audio" } },
      { say: "Created." },
    ])
    await page.goto("/assistant/")
    await send(page, "A coin sound [[sound]]")
    await allow(page, "create_asset")
    await reply(page, "Created.")
    const coin = (await apollo.get("/api/studio/assets")).assets[0].id as string
    await apollo.script("synth", [
      { tool: "run_pipeline", args: { asset_id: coin, pipeline: "sfx", params: { source: "procedural", preset: "pickup" } } },
      { say: "Synthesising." },
    ])
    await send(page, "Make it [[synth]]")
    await allow(page, "run_pipeline")
    await reply(page, "Synthesising.")
    await runsFinished(apollo)

    await page.goto("/reviews/")
    await approveGates(page, apollo)
    await page.goto(`/assets/view/?id=${coin}`)
    await page.getByRole("button", { name: "Publish v0001" }).click()
    await expect.poll(() => published(game.folder)).toContain(".wav")
  })

  await test.step("model a trap with a script and put it in the game", async () => {
    if (!blender) {
      test.info().annotations.push({ type: "not run", description: "3D asset: Blender isn't installed" })
      return
    }
    const trap = (await apollo.post("/api/studio/assets", { name: "Spikes", category: "prop" })).id as string
    const glb = path.join(game.folder, "apollo/incoming/spikes.glb")
    await apollo.script("spikes", [
      {
        tool: "run_build_script",
        args: {
          asset_id: trap,
          name: "spikes",
          code: `bpy.ops.mesh.primitive_cone_add(radius1=0.3, depth=0.6, location=(0, 0, 0.3))\nbpy.ops.export_scene.gltf(filepath=r"${glb}", export_format="GLB")`,
        },
      },
      { tool: "import_project_model", args: { path: "apollo/incoming/spikes.glb", name: "Spikes", asset_id: trap } },
      { say: "Modelled the spikes." },
    ])
    await page.goto("/assistant/")
    await send(page, "Model the spikes [[spikes]]")
    await allow(page, "import_project_model")
    await reply(page, "Modelled the spikes.")
    await runsFinished(apollo)
    await page.goto("/reviews/")
    await approveGates(page, apollo)
    await page.goto(`/assets/view/?id=${trap}`)
    await expect(page.getByText(/\d+ triangles ·/)).toBeVisible()
    await page.getByRole("button", { name: "Publish v0001" }).click()
    await expect.poll(() => published(game.folder)).toContain(".glb")
  })

  await test.step("commit what the person has so far", async () => {
    write(game, "export_presets.cfg", PRESET)
    commit(apollo, game, "design, assets and an export preset")
  })

  await test.step("the agent builds the task on its own branch, and its first try fails", async () => {
    await buildTask(page, apollo, "Place traps", "build", (build) => [
      { write: "traps.gd", text: traps({ buggy: true }) },
      { write: "tests/run_tests.gd", text: TESTS },
      { write: "tests/checks.txt", text: check(CRITERIA[0], "ok") + check(CRITERIA[1], "fail") },
      branchRuns(build),
      { write: "traps.gd", text: traps() },
      { write: "tests/checks.txt", text: check(CRITERIA[0], "ok") + check(CRITERIA[1], "ok") },
      { say: "First fix is in." },
    ])
    await allow(page, "traps.gd", "run_tests.gd", "checks.txt", "start_game", "traps.gd", "checks.txt")
    await reply(page, "First fix is in.")
    expect(existsSync(path.join(game.folder, "traps.gd")), "the main folder is untouched").toBe(false)
  })

  await test.step("an untested fix doesn't count; a test run on the branch does", async () => {
    await page.goto("/")
    await page.getByRole("button", { name: "Review", exact: true }).click()
    await expect(page.getByText("The code has changed since the tests ran.")).toBeVisible()
    await expect(page.getByText("Not checked")).toHaveCount(2)
    await page.getByRole("button", { name: "Run it" }).click()
    await click(page, "Run tests")
    // The branch holds code an agent wrote, so the first run of each version asks.
    await dialog(page).getByRole("button", { name: /^Run/ }).click()
    await expect(page.getByText("Tests passed")).toBeVisible()
  })

  await test.step("review the changes and merge them", async () => {
    await page.goto("/")
    await page.getByRole("button", { name: "Review", exact: true }).click()
    await expect(page.getByText("Passed", { exact: true })).toHaveCount(2)
    await expect(page.getByRole("main")).toContainText("func place(price: int)")
    await click(page, "Merge")
    await dialog(page).getByRole("button", { name: "Merge" }).click()
    await expect(page.getByText("Merged", { exact: true }).first()).toBeVisible()
    expect(read(game, "traps.gd")).toBe(traps())
    await page.goto("/")
    await expect(page.getByRole("combobox", { name: "Status of Place traps" })).toHaveValue("done")
  })

  await test.step("play it and pin what is missing", async () => {
    await page.goto("/play/")
    await click(page, "Run")
    await expect(page.getByLabel("Log")).toContainText("running")
    await click(page, "Screenshot")
    await page.getByRole("button", { name: "Pin a note on the picture" }).click({ position: { x: 60, y: 40 } })
    await page.getByRole("textbox", { name: "What is wrong here?" }).fill("Show the gold")
    await click(page, "Save note")
    await expect(page.getByRole("link", { name: "See the new task on the Overview" })).toBeVisible()
    await click(page, "Stop")
    commit(apollo, game, "the note")
  })

  await test.step("the agent fixes the note, and that is merged too", async () => {
    await buildTask(page, apollo, "Show the gold", "gold", () => [
      { write: "hud.gd", text: "extends Label\n\nfunc show_gold(gold: int) -> void:\n\ttext = str(gold)\n" },
      { say: "The gold is shown." },
    ])
    await allow(page, "hud.gd")
    await reply(page, "The gold is shown.")
    await expect(page.getByRole("log")).toContainText("Seen in the running game: Show the gold")
    await page.goto("/")
    await page.getByRole("button", { name: "Review", exact: true }).click()
    await click(page, "Merge")
    await dialog(page).getByRole("button", { name: "Merge" }).click()
    await expect(page.getByText("Merged", { exact: true }).first()).toBeVisible()
    expect(read(game, "hud.gd")).toContain("show_gold")
  })

  await test.step("test, export and play the build", async () => {
    await page.goto("/play/")
    for (const [button, result] of [["Run tests", "Tests passed"], ["Export", "Exported"]] as const) {
      await click(page, button)
      // What the agents wrote runs only after the person agrees.
      const asks = dialog(page).getByRole("button", { name: /^Run/ })
      if (await asks.isVisible()) await asks.click()
      await expect(page.getByText(result, { exact: true })).toBeVisible()
      expect((await finished(apollo)).run.exit_code).toBe(0)
    }
    await click(page, "Play build")
    await expect(page.getByLabel("Log")).toContainText("playing the build")
    await click(page, "Stop")
    await expect(page.getByText("Build passed", { exact: true })).toBeVisible()
  })

  await test.step("the overview tells how the game stands", async () => {
    await page.goto("/")
    for (const title of ["Place traps", "Show the gold"])
      await expect(page.getByRole("combobox", { name: `Status of ${title}` })).toHaveValue("done")
    for (const line of [/^Tests passed, /, /^Exported, /, /^Build played and passed, /])
      await expect(page.getByText(line)).toBeVisible()
    await page.goto("/settings/audit/")
    for (const action of ["studio.project.new", "assistant.approve", "studio.play.export"])
      await expect(page.getByRole("main")).toContainText(action)
  })
})

/** The files the game got from the asset library. */
function published(folder: string): string {
  const assets = path.join(folder, "assets")
  return existsSync(assets) ? readdirSync(assets, { recursive: true }).join("\n") : ""
}

/** Approve every gate that waits, on the Reviews page. */
async function approveGates(page: Page, apollo: Apollo) {
  for (let gate = 0; gate < 4; gate++) {
    await runsFinished(apollo)
    await page.reload()
    await expect(page.getByRole("heading", { name: "Reviews" }).first()).toBeVisible()
    const nothing = page.getByText("Nothing is waiting on you.")
    const button = page.getByRole("button", { name: "Approve", exact: true }).first()
    await expect(nothing.or(button)).toBeVisible()
    if (await nothing.isVisible()) return
    await button.click()
    // Toasts are dialogs too: take the one with Cancel, whose name stays while it's busy.
    const cancel = page.getByRole("button", { name: "Cancel", exact: true })
    const asking = page.getByRole("dialog").filter({ has: cancel })
    await asking.getByRole("button", { name: "Approve", exact: true }).click()
    await expect(asking).toHaveCount(0)
  }
}
