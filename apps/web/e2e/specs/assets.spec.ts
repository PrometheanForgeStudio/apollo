/**
 * Assets from the first run to the game: pipelines, review gates, the asset page, publishing and
 * an agent modelling with scripts. These run the real pipeline; the 3D ones run real Blender
 * and are skipped without it.
 */
import { execFileSync } from "node:child_process"
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs"
import path from "node:path"

import { runsFinished } from "../support/game"
import { find, PYTHON, REPO } from "../support/server"
import { approve, expect, send, test, type Apollo } from "../support/test"

const blender = find("blender", "APOLLO_BLENDER")

// The engine check of an asset is Godot's own; without Godot the stage is skipped.
test.use({ godot: "real" })

async function newAsset(apollo: Apollo, name: string, category: string, pipeline: string, params: object) {
  const asset = await apollo.post("/api/studio/assets", { name, category })
  await apollo.post(`/api/studio/assets/${asset.id}/run`, { pipeline, params })
  await runsFinished(apollo)
  return asset.id as string
}

/** Approve or reject on a gate's card, then in the dialog that asks to confirm it. */
async function decide(page: import("@playwright/test").Page, verdict: "Approve" | "Reject") {
  await page.getByRole("button", { name: verdict, exact: true }).click()
  await page.getByRole("dialog").getByRole("button", { name: verdict, exact: true }).click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
}

const latest = async (apollo: Apollo, id: string) =>
  (await apollo.get(`/api/studio/assets/${id}`)).versions_detail.at(-1)

test("a sound is synthesised, listed, listened to and deleted", async ({ page, apollo }) => {
  await apollo.newGame()
  await newAsset(apollo, "Coin", "audio", "sfx", { source: "procedural", preset: "pickup" })

  await page.goto("/assets/")
  await page.getByRole("textbox", { name: "Search assets" }).fill("no such thing")
  await expect(page.getByRole("link", { name: "Coin" })).toHaveCount(0)
  await page.getByRole("textbox", { name: "Search assets" }).fill("coi")
  await page.getByRole("link", { name: "Coin" }).click()
  await expect(page.getByRole("heading", { name: "Coin" })).toBeVisible()
  await expect(page.locator("audio").first()).toBeAttached()

  // The stages as a graph: a node for each, joined by what they read.
  await page.getByRole("tab", { name: "Workflow" }).click()
  const canvas = page.getByRole("group", { name: "Pipeline stages as a graph" })
  await expect(canvas.locator(".react-flow__node").first()).toBeVisible()
  await expect(canvas.locator(".react-flow__edge").first()).toBeAttached()
  await page.getByRole("tab", { name: "Stages" }).click()
  await expect(canvas).toHaveCount(0)

  for (const tab of ["Validation", "Licence", "History", "Provenance", "Export"]) {
    await page.getByRole("tab", { name: tab }).click()
    await expect(page.getByRole("tabpanel", { name: tab })).toBeVisible()
  }

  await page.getByRole("button", { name: "Delete", exact: true }).click()
  await page.getByRole("alertdialog").or(page.getByRole("dialog")).getByRole("button", { name: /^Delete/ }).click()
  await expect(page).toHaveURL(/\/assets\/$/)
  await expect(page.getByRole("link", { name: "Coin" })).toHaveCount(0)
})

test.describe("3D", () => {
  test.skip(!blender, "Blender isn't installed")
  test.setTimeout(240_000)

  test("a prop waits at both review gates, is exported and published", async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const id = await newAsset(apollo, "Crate", "prop", "prop-3d", { source: "procedural" })

    await page.goto("/reviews/")
    await expect(page.getByText("Stage validate, gate after it runs.")).toBeVisible()
    await page.getByRole("link", { name: "Look at the asset first" }).click()
    await expect(page.getByText(/\d+ triangles ·/)).toBeVisible()
    for (const view of ["Clay", "Normals", "Wire", "Lit"])
      await page.getByRole("button", { name: view, exact: true }).click()
    await expect(page.getByRole("tabpanel", { name: "Validation" })).toContainText("0 errors")
    await expect(page.getByRole("button", { name: /^Publish/ })).toBeDisabled()

    await page.goto("/reviews/")
    await decide(page, "Approve")
    await expect(page.getByText("Stage package, gate before it runs.")).toBeVisible({ timeout: 90_000 })
    await runsFinished(apollo)
    await decide(page, "Approve")
    await expect(page.getByText("Nothing is waiting on you.")).toBeVisible({ timeout: 90_000 })
    await runsFinished(apollo)
    expect((await latest(apollo, id)).status).toBe("completed")

    await page.goto(`/assets/view/?id=${id}`)
    await page.getByRole("button", { name: "Publish v0001" }).click()
    await expect(page.getByRole("button", { name: /The game has v0001|Publish v0001/ })).toBeVisible()
    await expect.poll(() => existsSync(path.join(game.folder, "assets"))).toBe(true)
    expect(readdirSync(path.join(game.folder, "assets"), { recursive: true }).join()).toContain(".glb")

    await page.getByRole("button", { name: "Add a note" }).click()
    await page.getByRole("textbox", { name: "What should change" }).fill("Make the lid darker")
    await page.getByRole("button", { name: "Add the note" }).click()
    await expect(page.getByText("Make the lid darker")).toBeVisible()
  })

  test("a workflow run again shows what it took from the version before", async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const asset = await apollo.post("/api/studio/assets", { name: "Urn", category: "prop" })
    const file = path.join(game.folder, "urn.workflow.json")
    writeFileSync(
      file,
      JSON.stringify({
        schema: "apollo.workflow/1",
        id: "urn",
        nodes: [
          { id: "source", type: "mesh.procedural", title: "Make the urn" },
          { id: "measure", type: "mesh.inspect" },
        ],
        edges: [{ source: "source", sourcePort: "mesh", target: "measure", targetPort: "mesh" }],
      })
    )
    // Only the command line runs a workflow file.
    for (let i = 0; i < 2; i++)
      execFileSync(PYTHON, ["-m", "tools", "asset", "run", asset.id, "--workflow", file], {
        cwd: path.join(REPO, "packages/pipeline"),
        env: {
          ...process.env,
          HOME: apollo.home,
          USERPROFILE: apollo.home,
          APOLLO_LIBRARY: path.join(game.folder, "apollo/assets"),
        },
      })

    await page.goto(`/assets/view/?id=${asset.id}`)
    const stage = page.getByRole("listitem").filter({ hasText: "Make the urn" })
    await expect(stage).toContainText("From v0001, unchanged")
    await page.getByRole("tab", { name: "Workflow" }).click()
    const urn = page.locator(".react-flow__node").filter({ hasText: "Make the urn" })
    await expect(urn).toContainText("From v0001, unchanged")
    // The connection leaves the port it names, in the colour of a mesh.
    await expect(urn.locator('.react-flow__handle[data-handleid="mesh"]')).toBeAttached()
    await expect(page.locator(".react-flow__edge-path")).toHaveCSS("stroke", "rgb(139, 92, 246)")
  })

  test("a gate is decided on its node, and the workflow goes on", async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const asset = await apollo.post("/api/studio/assets", { name: "Banner", category: "prop" })
    const picture = path.join(game.folder, "banner.png")
    // One pixel, so the picture on the node really loads.
    writeFileSync(
      picture,
      Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "base64"
      )
    )
    const file = path.join(game.folder, "banner.workflow.json")
    writeFileSync(
      file,
      JSON.stringify({
        schema: "apollo.workflow/1",
        id: "banner",
        nodes: [{ id: "picture", type: "file.picture", params: { path: picture }, approval: "after" }],
        edges: [],
      })
    )
    execFileSync(PYTHON, ["-m", "tools", "asset", "run", asset.id, "--workflow", file], {
      cwd: path.join(REPO, "packages/pipeline"),
      env: {
        ...process.env,
        HOME: apollo.home,
        USERPROFILE: apollo.home,
        APOLLO_LIBRARY: path.join(game.folder, "apollo/assets"),
      },
    })

    await page.goto(`/assets/view/?id=${asset.id}`)
    await page.getByRole("tab", { name: "Workflow" }).click()
    const node = page.locator(".react-flow__node").filter({ hasText: "Picture from a file" })
    await expect(node.getByRole("img", { name: /source/ })).toHaveJSProperty("naturalWidth", 1)
    await node.getByRole("button", { name: "Approve", exact: true }).click()
    await page.getByRole("dialog").getByRole("button", { name: "Approve", exact: true }).click()
    await expect(node.getByRole("button", { name: "Approve", exact: true })).toHaveCount(0)
    await expect.poll(async () => (await latest(apollo, asset.id)).status).toBe("completed")
  })

  test("a node of a workflow runs again from its menu, on the project's files only", async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const asset = await apollo.post("/api/studio/assets", { name: "Vase", category: "prop" })
    const file = path.join(game.folder, "vase.workflow.json")
    writeFileSync(
      file,
      JSON.stringify({
        schema: "apollo.workflow/1",
        id: "vase",
        nodes: [
          { id: "source", type: "mesh.procedural", title: "Make the vase" },
          { id: "measure", type: "mesh.inspect", title: "Measure the vase" },
        ],
        edges: [{ source: "source", sourcePort: "mesh", target: "measure", targetPort: "mesh" }],
      })
    )
    execFileSync(PYTHON, ["-m", "tools", "asset", "run", asset.id, "--workflow", file], {
      cwd: path.join(REPO, "packages/pipeline"),
      env: {
        ...process.env,
        HOME: apollo.home,
        USERPROFILE: apollo.home,
        APOLLO_LIBRARY: path.join(game.folder, "apollo/assets"),
      },
    })

    await page.goto(`/assets/view/?id=${asset.id}`)
    await page.getByRole("tab", { name: "Workflow" }).click()
    await page.getByRole("button", { name: "Actions for Make the vase" }).click()
    await page.getByRole("menuitem", { name: "Run up to here" }).click()
    await expect.poll(async () => (await latest(apollo, asset.id)).version).toBe("v0002")
    await runsFinished(apollo)
    const upTo = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0002`)
    expect(Object.keys(upTo.stages)).toEqual(["source"])
    expect(upTo.stages.source.from).toBe("v0001")

    await page.getByRole("button", { name: "Actions for Make the vase" }).click()
    await page.getByRole("menuitem", { name: "Run this node again" }).click()
    await expect.poll(async () => (await latest(apollo, asset.id)).version).toBe("v0003")
    await runsFinished(apollo)
    const again = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0003`)
    expect(again.stages.source.from).toBeUndefined()
    expect(again.status).toBe("completed")

    // A workflow that names a file outside the project does not run from the web.
    const outside = path.join(apollo.home, "outside.glb")
    writeFileSync(outside, "not read")
    const record = path.join(game.folder, "apollo/assets", asset.id, "v0001/version.json")
    const made = JSON.parse(readFileSync(record, "utf-8"))
    made.workflow.nodes = [{ id: "source", type: "file.mesh", params: { path: outside } }]
    made.workflow.edges = []
    writeFileSync(record, JSON.stringify(made))
    const run = await apollo.post(`/api/studio/assets/${asset.id}/run`, {
      pipeline: "workflow-vase",
      from_version: "v0001",
      until: "source",
    })
    await runsFinished(apollo)
    const refused = await apollo.get(`/api/studio/runs/${run.id}`)
    expect(refused.run.status).toBe("failed")
    // The stream ends by itself, the run being over.
    const log = await apollo.api.get(`/api/studio/runs/${run.id}/log`)
    expect(await log.text()).toContain("is not inside the project")
    expect((await latest(apollo, asset.id)).version).toBe("v0003")
  })

  test("a new version runs again from a stage and keeps what came before", async ({ page, apollo }) => {
    await apollo.newGame()
    const id = await newAsset(apollo, "Barrel", "prop", "prop-3d", { source: "procedural" })

    await page.goto(`/assets/view/?id=${id}`)
    const stage = page.getByRole("listitem").filter({ hasText: "Clean up for a game engine" })
    await stage.getByRole("button", { name: "Run again from here" }).click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Triangle budget (empty: as before)").fill("100")
    await dialog.getByRole("button", { name: "Run again from here" }).click()
    await expect(dialog).toHaveCount(0)
    await runsFinished(apollo)

    const made = await apollo.get(`/api/studio/assets/${id}/versions/v0002`)
    expect(made.stages.source.from).toBe("v0001")
    expect(made.stages.process.from).toBeUndefined()
    expect(made.params.max_triangles).toBe(100)
    expect(made.status).toBe("awaiting-approval")
  })

  test("a rejected gate stops the asset", async ({ page, apollo }) => {
    await apollo.newGame()
    const id = await newAsset(apollo, "Barrel", "prop", "prop-3d", { source: "procedural", recipe: "barrel" })
    await page.goto("/reviews/")
    await decide(page, "Reject")
    await expect(page.getByText("Nothing is waiting on you.")).toBeVisible()
    await runsFinished(apollo)
    await expect.poll(async () => (await latest(apollo, id)).status).toBe("rejected")
  })

  test("the assistant models an asset with a script and imports it", async ({ page, apollo }) => {
    const game = await apollo.newGame()
    const glb = path.join(game.folder, "apollo/incoming/torch.glb").replaceAll("\\", "/")
    await apollo.script("model", [
      { tool: "create_asset", args: { name: "Torch", category: "prop" } },
      { say: "Made the asset." },
    ])
    await page.goto("/assistant/")
    await send(page, "I need a wall torch [[model]]")
    await approve(page, "create_asset")
    await expect(page.getByRole("log")).toContainText("Made the asset.")
    const { assets } = await apollo.get("/api/studio/assets")
    const id = assets.find((a: { name: string }) => a.name === "Torch").id as string

    await apollo.script("build", [
      {
        tool: "run_build_script",
        args: {
          asset_id: id,
          name: "handle",
          look: false,
          code: `bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.6, location=(0, 0, 0.3))\nbpy.ops.export_scene.gltf(filepath=r"${glb}", export_format="GLB")`,
        },
      },
      { tool: "import_project_model", args: { path: "apollo/incoming/torch.glb", name: "Torch", asset_id: id } },
      { say: "Imported the torch." },
    ])
    await send(page, "Build it [[build]]")
    await approve(page, "import_project_model")
    await expect(page.getByRole("log")).toContainText("Imported the torch.")
    await runsFinished(apollo)

    await page.goto(`/assets/view/?id=${id}`)
    await expect(page.getByRole("button", { name: /^v0001/ })).toBeVisible()
    await expect(page.getByText(/\d+ triangles ·/)).toBeVisible()

    // The agent's script is a node of the version's workflow.
    await page.getByRole("tab", { name: "Workflow" }).click()
    await page.getByRole("button", { name: "Edit workflow" }).click()
    await page.locator(".react-flow__node").filter({ hasText: "mesh.build" }).click()
    const script = page.getByLabel("script *")
    await expect(script).toHaveValue(/primitive_cylinder_add/)
    await script.fill((await script.inputValue()).replace("depth=0.6", "depth=0.9"))
    await script.blur()
    await page.getByRole("button", { name: "Save", exact: true }).click()
    await page.getByRole("button", { name: "Run", exact: true }).click()
    await page.getByRole("dialog").getByRole("button", { name: "Run", exact: true }).click()

    // Changed here, so a person reads it before it runs: the node does not offer to approve it.
    const step = page.locator(".react-flow__node").filter({ hasText: "mesh.build" })
    await expect(step.getByRole("button", { name: "Approve", exact: true })).toHaveCount(0)
    await step.getByRole("button", { name: "Read it in Stages first" }).click()
    await expect(page).toHaveURL(new RegExp(`/assets/view/\\?id=${id}`))
    await expect(page.locator('pre[aria-label="build"]')).toContainText("depth=0.9")
    await decide(page, "Approve")
    await runsFinished(apollo)
    await expect.poll(async () => (await latest(apollo, id)).status).toBe("completed")
  })
})

test("Make it with the assistant types the request into the chat", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.goto("/assets/new/")
  await page.getByRole("button", { name: "Use The assistant models it in Blender" }).click()
  await page.getByRole("textbox", { name: "Name" }).fill("Lantern")
  await page.getByRole("button", { name: "Make it with the assistant" }).click()
  await expect(page).toHaveURL(/\/assistant\/\?ask=/)
  await expect(page.getByRole("textbox", { name: "Message" })).toHaveValue(/Make the model for the asset/, {
    timeout: 5_000,
  })
})

test("a batch makes one asset for every line", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.goto("/assets/batch/")
  await page.getByRole("textbox", { name: "Title" }).fill("Tavern props")
  await page.getByRole("textbox", { name: "Assets" }).fill("Stool | oak stool\nMug | pewter mug")
  await page.getByRole("button", { name: "Create 2 assets" }).click()
  await expect(page.getByText("Batch created")).toBeVisible()
  await page.goto("/assets/")
  await expect(page.getByRole("link", { name: "Stool" })).toBeVisible()
  await expect(page.getByRole("link", { name: "Mug" })).toBeVisible()
})
