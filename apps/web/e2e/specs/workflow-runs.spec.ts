/** What the editor does with runs: many at once, up to one node, and changes from outside. */
import fs from "node:fs"
import path from "node:path"

import { runsFinished } from "../support/game"
import { find } from "../support/server"
import { expect, test } from "../support/test"

const blender = find("blender", "APOLLO_BLENDER")

const workflow = {
  schema: "apollo.workflow/1",
  id: "pair",
  nodes: [
    { id: "shape", type: "mesh.procedural", position: { x: 0, y: 0 } },
    { id: "inspect", type: "mesh.inspect", position: { x: 330, y: 0 } },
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

function write(folder: string, graph: object) {
  const file = path.join(folder, "apollo/workflows/pair.workflow.json")
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, JSON.stringify(graph))
}

test("a change saved elsewhere is loaded and can be undone, and the graph exports", async ({
  page,
  apollo,
}) => {
  const game = await apollo.newGame()
  write(game.folder, workflow)
  await page.goto("/workflows/edit/?id=pair")
  const nodes = page.locator(".react-flow__node")
  await expect(nodes).toHaveCount(2)

  const { revision } = await apollo.get("/api/studio/workflows/pair")
  await apollo.put("/api/studio/workflows/pair", {
    workflow: { ...workflow, nodes: [workflow.nodes[0]], edges: [] },
    revision,
  })
  await expect(nodes).toHaveCount(1)
  await page.getByRole("button", { name: "Undo" }).click()
  await expect(nodes).toHaveCount(2)

  const download = page.waitForEvent("download")
  await page.getByRole("button", { name: "Export" }).click()
  expect((await download).suggestedFilename()).toBe("pair.workflow.json")

  await page.getByRole("button", { name: "Ask Apollo" }).click()
  await expect(
    page.getByRole("complementary", { name: "Assistant" })
  ).toBeVisible()
})

test("a run goes up to a node, and a batch makes an asset per row", async ({
  page,
  apollo,
}) => {
  test.skip(!blender, "needs Blender")
  const game = await apollo.newGame()
  write(game.folder, workflow)
  const asset = await apollo.post("/api/studio/assets", {
    name: "Box",
    category: "prop",
  })
  await page.goto("/workflows/edit/?id=pair")

  const shape = page
    .locator(".react-flow__node")
    .filter({ hasText: "mesh.procedural" })
  await shape.getByRole("button", { name: "Run up to here" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Box" }).click()
  await dialog.getByRole("button", { name: "Run", exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`asset=${asset.id}`))
  await runsFinished(apollo)
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.stages.shape.status).toBe("completed")
  expect(made.stages.inspect).toBeUndefined()

  await page.getByRole("button", { name: "Batch run" }).click()
  await dialog.getByLabel("Asset name 1").fill("Crate one")
  await dialog.getByRole("button", { name: "Add row" }).click()
  await dialog.getByLabel("Asset name 2").fill("Crate two")
  await dialog.getByRole("button", { name: "Run rows: 2" }).click()
  await expect(dialog.getByText("completed")).toHaveCount(2, {
    timeout: 90_000,
  })
})
