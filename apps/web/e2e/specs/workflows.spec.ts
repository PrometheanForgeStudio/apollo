/** The workflow editor: a graph put together by hand, taken back, saved and run. */
import fs from "node:fs"
import path from "node:path"

import { type Locator, type Page } from "@playwright/test"

import { runsFinished } from "../support/game"
import { find } from "../support/server"
import { expect, test } from "../support/test"

const blender = find("blender", "APOLLO_BLENDER")

const node = (page: Page, type: string) =>
  page.locator(".react-flow__node").filter({ hasText: type })
const port = (of: Locator, side: "source" | "target", name: string) =>
  of.locator(`.react-flow__handle.${side}[data-handleid="${name}"]`)
const edges = (page: Page) => page.locator(".react-flow__edge")

async function add(page: Page, type: string) {
  await page.getByRole("button", { name: "Add node" }).click()
  const picker = page.getByRole("dialog")
  await picker.getByLabel("Search nodes").fill(type)
  await picker
    .getByRole("button")
    .filter({ has: page.getByText(type, { exact: true }) })
    .click()
  await expect(node(page, type)).toBeVisible()
}

async function wire(page: Page, from: Locator, to: Locator) {
  await from.hover()
  await page.mouse.down()
  await to.hover()
  await page.mouse.up()
}

test("a workflow is built, undone, redone, saved and run", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Stool",
    category: "prop",
  })

  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  await page.getByRole("dialog").getByLabel("Name").fill("Make a stool")
  await page.getByRole("button", { name: "Create" }).click()
  await expect(page).toHaveURL(/\/workflows\/edit\/\?id=make-a-stool/)
  const run = page.getByRole("button", { name: "Run", exact: true })

  await add(page, "mesh.procedural")
  await add(page, "mesh.inspect")
  // Half a graph is kept as a draft, and says what it lacks.
  await expect(
    page.getByRole("alert").filter({ hasText: "nothing is connected to mesh" })
  ).toBeVisible()
  await expect(run).toBeDisabled()
  await page.getByRole("button", { name: "Fit View" }).click()

  await wire(
    page,
    port(node(page, "mesh.procedural"), "source", "mesh"),
    port(node(page, "mesh.inspect"), "target", "mesh")
  )
  await expect(edges(page)).toHaveCount(1)
  await expect(
    page.getByRole("alert").filter({ hasText: "nothing is connected" })
  ).toHaveCount(0)

  // Undo and redo, by the buttons and by the keys.
  await page.getByRole("button", { name: "Undo" }).click()
  await expect(edges(page)).toHaveCount(0)
  await page.getByRole("button", { name: "Redo" }).click()
  await expect(edges(page)).toHaveCount(1)
  await node(page, "mesh.inspect").click()
  await page.keyboard.press("Delete")
  await expect(node(page, "mesh.inspect")).toHaveCount(0)
  await page.keyboard.press("ControlOrMeta+z")
  await expect(node(page, "mesh.inspect")).toHaveCount(1)
  await expect(edges(page)).toHaveCount(1)

  // A setting is one step, and a text field keeps its own undo while it has the focus.
  await node(page, "mesh.procedural").click()
  const title = page.getByLabel("Title")
  await title.fill("Carve the stool")
  await title.press("Enter")
  // The node is selected, so its name is in its field.
  await expect(title).toHaveValue("Carve the stool")
  await page.getByRole("button", { name: "Undo" }).click()
  await expect(title).toHaveValue("")
  await page.getByRole("button", { name: "Redo" }).click()

  await page.getByRole("button", { name: "Save" }).click()
  await expect(page.getByRole("button", { name: "Save" })).toBeDisabled()
  await page.reload()
  await expect(node(page, "mesh.procedural")).toContainText("Carve the stool")
  await expect(edges(page)).toHaveCount(1)

  if (!blender) return
  await run.click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Stool" }).click()
  await dialog.getByRole("button", { name: "Run", exact: true }).click()
  // The run stays on the canvas, and its nodes show how it went.
  await expect(page).toHaveURL(new RegExp(`asset=${asset.id}`))
  await runsFinished(apollo)
  await expect
    .poll(
      async () =>
        (await apollo.get(`/api/studio/assets/${asset.id}`)).versions_detail.at(
          -1
        )?.status
    )
    .toBe("completed")
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.pipeline).toBe("workflow-make-a-stool")
  await expect(node(page, "mesh.inspect")).toContainText("completed")
  await page.reload()
  await expect(node(page, "mesh.inspect")).toContainText("completed")
})

test("a built-in is a starting point, and numbered ports grow as they are wired", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Name").fill("Sprites")
  await dialog.getByRole("combobox").click()
  await page.getByRole("option", { name: "Sprite from a description" }).click()
  await dialog.getByRole("button", { name: "Create" }).click()

  // The drawing is in the first picture port, and a second one waits.
  const sprites = node(page, "image.sprites")
  await expect(port(sprites, "target", "image_1")).toBeVisible()
  await expect(port(sprites, "target", "image_2")).toBeVisible()
  await expect(port(sprites, "target", "image_3")).toHaveCount(0)
  await expect(
    page.getByRole("button", { name: "Run", exact: true })
  ).toBeEnabled()
  const before = await edges(page).count()
  await page.getByRole("button", { name: "Fit View" }).click()
  await wire(
    page,
    port(node(page, "image.remove-background"), "source", "image"),
    port(sprites, "target", "image_2")
  )
  await expect(edges(page)).toHaveCount(before + 1)
  await expect(port(sprites, "target", "image_3")).toBeVisible()

  // The description is asked for at each run.
  await page.getByRole("button", { name: "Save" }).click()
  await page.getByRole("button", { name: "Run", exact: true }).click()
  await expect(page.getByRole("dialog").getByLabel("Description")).toHaveValue(
    ""
  )
})

test("every starting point is drawn, with its connections, and can be run", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const errors: string[] = []
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()))
  const { templates } = await apollo.get("/api/studio/workflow-templates")
  // Every template in the library is opened, so the time allowed grows with it.
  test.setTimeout(90_000 + templates.length * 12_000)
  for (const { id, title } of templates) {
    const { workflow } = await apollo.get(
      `/api/studio/workflow-templates/${id}`
    )
    await page.goto("/workflows/")
    await page
      .getByRole("button", { name: `Use ${title}`, exact: true })
      .click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Name").fill(`From ${id}`)
    await dialog.getByRole("button", { name: "Create" }).click()
    // A frame around nodes is drawn as a node too.
    await expect(page.locator(".react-flow__node")).toHaveCount(
      workflow.nodes.length + (workflow.groups?.length ?? 0)
    )
    // A connection to a port that is not drawn would be missing.
    await expect(edges(page)).toHaveCount(workflow.edges.length)
    await expect(
      page.getByRole("button", { name: "Run", exact: true })
    ).toBeEnabled()
  }
  expect(errors).toEqual([])
})

test("a setting of several lines keeps them, and leaving a field changes nothing", async ({
  page,
  apollo,
}) => {
  const game = await apollo.newGame()
  const file = path.join(game.folder, "apollo/workflows/lines.workflow.json")
  const prompts = "An object waves.\nAn object jumps."
  const workflow = {
    schema: "apollo.workflow/1",
    id: "lines",
    nodes: [
      {
        id: "say",
        type: "rig.animate-text",
        position: { x: 0, y: 0 },
        params: { prompts },
      },
    ],
    edges: [],
  }
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, JSON.stringify(workflow))
  await page.goto("/workflows/edit/?id=lines")
  await page.locator(".react-flow__node").click()
  const field = page.getByLabel("prompts *")
  const save = page.getByRole("button", { name: "Save" })
  await expect(field).toHaveValue(prompts)
  await field.focus()
  await field.blur()
  await expect(save).toBeDisabled()

  await field.fill(`${prompts}\nAn object bows.`)
  await field.blur()
  await save.click()
  await expect(save).toBeDisabled()
  const kept = JSON.parse(fs.readFileSync(file, "utf-8")).nodes[0].params
    .prompts as string
  expect(kept.split("\n").sort()).toEqual([
    "An object bows.",
    "An object jumps.",
    "An object waves.",
  ])
})

test("a script keeps its lines in the editor", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  await page.getByRole("dialog").getByLabel("Name").fill("Scripted")
  await page.getByRole("button", { name: "Create" }).click()

  await add(page, "text.script")
  await node(page, "text.script").click()
  const script = page.getByLabel("script *")
  const lines = "import bpy\nprint(bpy.app.version)"
  await script.fill(lines)
  // Leaving the field keeps what was typed; coming back and leaving again must not flatten it.
  await page.getByLabel("Title").click()
  await script.click()
  await page.getByLabel("Title").click()
  await expect(script).toHaveValue(lines)
})

test("a script node says that it waits, and there is one of it", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  await page.getByRole("dialog").getByLabel("Name").fill("Gated")
  await page.getByRole("button", { name: "Create" }).click()

  await add(page, "text.script")
  await add(page, "mesh.change")
  await add(page, "market.download")
  for (const type of ["mesh.change", "market.download"]) {
    await node(page, type).click()
    await expect(
      page.locator(".react-flow__node.selected").getByLabel("Approval")
    ).toContainText("Before it runs")
  }

  await page.getByRole("button", { name: "Add node" }).click()
  for (const type of ["text.script", "mesh.change", "market.download"])
    await expect(
      page.getByRole("dialog").getByRole("button", { name: type }).first()
    ).toBeDisabled()
})

test("a script is asked for at each run and keeps its lines", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Bench",
    category: "prop",
  })
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Name").fill("Build it")
  await dialog.getByRole("combobox").click()
  await page.getByRole("option", { name: "Model from a script" }).click()
  await dialog.getByRole("button", { name: "Create" }).click()
  await page.getByRole("button", { name: "Run", exact: true }).click()

  const run = dialog.getByRole("button", { name: "Run", exact: true })
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Bench" }).click()
  await expect(run).toBeDisabled()
  const lines = "import bpy\nprint(bpy.app.version)"
  await dialog.getByLabel("Blender script").fill(lines)
  await run.click()
  await expect(page).toHaveURL(new RegExp(`asset=${asset.id}`))
  await runsFinished(apollo)

  // The script reaches the run as it was typed.
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.workflow.inputs.script).toBeDefined()
  expect(made.params.script).toBe(lines)
  // Without Blender the run stops before it gets as far as asking.
  if (blender) expect(made.status).toBe("awaiting-approval")
})

test("a gate of a run is decided on its node", async ({ page, apollo }) => {
  test.skip(!blender, "needs Blender")
  const game = await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Chair",
    category: "prop",
  })
  const file = path.join(game.folder, "apollo/workflows/gated.workflow.json")
  const workflow = {
    schema: "apollo.workflow/1",
    id: "gated",
    nodes: [
      { id: "shape", type: "mesh.procedural", approval: "after" },
      { id: "inspect", type: "mesh.inspect" },
    ],
    edges: [
      {
        source: "shape",
        sourcePort: "mesh",
        target: "inspect",
        targetPort: "mesh",
      },
    ],
  }
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, JSON.stringify(workflow))

  await page.goto("/workflows/edit/?id=gated")
  await page.getByRole("button", { name: "Run", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Chair" }).click()
  await dialog.getByRole("button", { name: "Run", exact: true }).click()
  await runsFinished(apollo)

  const shape = node(page, "mesh.procedural")
  await shape.getByRole("button", { name: "Reject" }).click()
  await dialog.getByRole("button", { name: "Reject" }).click()
  await expect(shape).toContainText("rejected")
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.approvals[0].state).toBe("rejected")
})

test("a version's workflow is opened from the asset, and runs on it", async ({
  page,
  apollo,
}) => {
  test.skip(!blender, "Blender is not installed")
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Box",
    category: "prop",
  })
  await apollo.post(`/api/studio/assets/${asset.id}/run`, {
    pipeline: "prop-3d",
    params: { recipe: "crate" },
  })
  await runsFinished(apollo)

  await page.goto(`/assets/view/?id=${asset.id}`)
  await page.getByRole("tab", { name: "Workflow" }).click()
  await page.getByRole("button", { name: "Edit workflow" }).click()
  await expect(page).toHaveURL(
    new RegExp(`/workflows/edit/\\?asset=${asset.id}$`)
  )
  // Before it has run, the nodes show what the version made.
  await expect(node(page, "mesh.process")).toContainText("completed", {
    ignoreCase: true,
  })
  await page.getByRole("button", { name: "Run", exact: true }).click()
  // It is the asset's own, so there is no asset to pick.
  await expect(page.getByRole("dialog").getByRole("combobox")).toHaveCount(0)
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Run", exact: true })
    .click()
  // The run stays on the canvas; wait for its version before waiting for it to end.
  await expect
    .poll(
      async () =>
        (await apollo.get(`/api/studio/assets/${asset.id}`)).versions_detail.at(
          -1
        ).version
    )
    .toBe("v0002")
  await runsFinished(apollo)
  const second = await apollo.get(
    `/api/studio/assets/${asset.id}/versions/v0002`
  )
  expect(second.stages.process.from).toBe("v0001")
})

test("a setting is asked for at a run, and a node's provider chosen", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await apollo.put("/api/studio/workflows/asked", {
    new: true,
    workflow: {
      schema: "apollo.workflow/1",
      id: "asked",
      nodes: [],
      edges: [],
    },
  })
  await page.goto("/workflows/edit/?id=asked")
  await add(page, "image.generate")
  await page.getByLabel("prompt *").fill("a red chair")
  await page.getByLabel("prompt *").blur()
  const asked = page.getByRole("switch", { name: "Ask for prompt at each run" })
  await asked.click()
  await expect(page.getByText("Taken from the input prompt")).toBeVisible()
  // What was written is now what a run gets when it says nothing.
  await expect(page.getByLabel("prompt *")).toHaveValue("a red chair")

  await page.getByRole("combobox", { name: "Provider" }).click()
  await page.getByRole("option", { name: "qwen-image" }).click()
  await page.getByRole("button", { name: "Save" }).click()
  await expect
    .poll(async () => {
      const { workflow } = await apollo.get("/api/studio/workflows/asked")
      return [workflow.inputs, workflow.nodes[0].provider]
    })
    .toEqual([
      { prompt: { title: "prompt", default: "a red chair" } },
      "qwen-image",
    ])

  await asked.click()
  await expect(page.getByText("Taken from the input prompt")).toHaveCount(0)
  await expect(page.getByLabel("prompt *")).toHaveValue("a red chair")
})

test("an asset is made from a workflow, and only becomes standard when saved as one", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await page.goto("/assets/new/")
  await page
    .getByRole("button", { name: "Use Synthesised sound effect" })
    .click()
  await page.getByRole("textbox", { name: "Name" }).fill("Coin")
  await page.getByRole("button", { name: "Create and run" }).click()
  await expect(page).toHaveURL(/\/workflows\/edit\/\?asset=coin-/)
  await runsFinished(apollo)
  expect((await apollo.get("/api/studio/workflows")).workflows).toEqual([])

  await page.getByRole("button", { name: "Save as standard workflow" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByRole("textbox", { name: "Name" }).fill("Coin sounds")
  await dialog.getByRole("button", { name: "Create" }).click()
  await expect
    .poll(async () =>
      (await apollo.get("/api/studio/workflows")).workflows.map(
        (w: { id: string }) => w.id
      )
    )
    .toEqual(["coin-sounds"])
})
