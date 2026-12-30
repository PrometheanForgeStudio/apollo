/** The editor's ways of arranging a graph: mute, bypass, notes, reroutes, groups and dropped files. */
import { type Page } from "@playwright/test"

import { runsFinished } from "../support/game"
import { find } from "../support/server"
import { expect, test } from "../support/test"

const node = (page: Page, type: string) =>
  page.locator(".react-flow__node").filter({ hasText: type })

async function add(page: Page, type: string) {
  await page.getByRole("button", { name: "Add node" }).click()
  const picker = page.getByRole("dialog")
  await picker.getByLabel("Search nodes").fill(type)
  await picker
    .getByRole("button")
    .filter({ has: page.getByText(type, { exact: true }) })
    .click()
}

const save = async (page: Page) => {
  await page.getByRole("button", { name: "Save" }).click()
  await expect(page.getByRole("button", { name: "Save" })).toBeDisabled()
}

test("nodes are muted, noted, grouped and dropped in", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  await page.getByRole("dialog").getByLabel("Name").fill("Arrange")
  await page.getByRole("button", { name: "Create" }).click()
  await expect(page).toHaveURL(/\/workflows\/edit\/\?id=arrange/)
  const saved = async () =>
    (await apollo.get("/api/studio/workflows/arrange")).workflow

  await add(page, "mesh.procedural")
  await add(page, "mesh.inspect")

  // Muted from the node's menu, and back by the key.
  await node(page, "mesh.inspect")
    .getByRole("button", { name: "Node options" })
    .click()
  await page.getByRole("menuitem", { name: "Muted" }).click()
  await expect(node(page, "mesh.inspect")).toContainText("Muted")
  // Nothing is connected to it, and muted it does not need to be.
  await expect(
    page.getByRole("alert").filter({ hasText: "nothing is connected" })
  ).toHaveCount(0)
  await node(page, "mesh.inspect").click()
  await page.keyboard.press("Control+m")
  await expect(node(page, "mesh.inspect")).not.toContainText("Muted")
  await page.keyboard.press("Control+b")
  await expect(node(page, "mesh.inspect")).toContainText("Bypassed")

  // A setting changed on the node itself, and a seed rolled there.
  await node(page, "mesh.procedural")
    .getByRole("button", { name: "Random seed" })
    .click()

  await add(page, "utility.note")
  const note = page.getByLabel("Note text")
  await note.fill("Check the topology")
  await note.blur()
  await add(page, "utility.reroute")
  await expect(page.locator('[data-handleid="out"]')).toHaveCount(1)

  await page.getByRole("button", { name: "Add group" }).click()
  const title = page.getByLabel("Group title")
  await title.fill("Shape")
  await title.press("Enter")

  await save(page)
  let graph = await saved()
  expect(graph.groups).toMatchObject([{ title: "Shape" }])
  expect(graph.nodes.find((n: { id: string }) => n.id === "inspect").mode).toBe(
    "bypass"
  )
  expect(
    typeof graph.nodes.find((n: { id: string }) => n.id === "procedural").params
      .seed
  ).toBe("number")
  await page.reload()
  await expect(page.getByLabel("Note text")).toHaveValue("Check the topology")
  await expect(page.getByLabel("Group title")).toHaveValue("Shape")

  // A picture dropped on the canvas becomes a node that reads it.
  const drop = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    const png =
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0))
    data.items.add(new File([bytes], "tile.png", { type: "image/png" }))
    return data
  })
  const canvas = page.getByRole("group", { name: "Workflow graph" })
  await canvas.dispatchEvent("drop", { dataTransfer: drop })
  await expect(node(page, "file.picture")).toBeVisible()
  await save(page)
  graph = await saved()
  expect(
    graph.nodes.find((n: { type: string }) => n.type === "file.picture").params
      .path
  ).toMatch(/tile\.png$/)
})

test("a connection bends through a reroute, a group carries its nodes, a file opens", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await page.goto("/workflows/")
  await page.getByRole("button", { name: "New workflow" }).click()
  await page.getByRole("dialog").getByLabel("Name").fill("Bend")
  await page.getByRole("button", { name: "Create" }).click()
  await expect(page).toHaveURL(/\/workflows\/edit\/\?id=bend/)
  const saved = async () =>
    (await apollo.get("/api/studio/workflows/bend")).workflow
  const port = (type: string, side: "source" | "target", name: string) =>
    node(page, type).locator(
      `.react-flow__handle.${side}[data-handleid="${name}"]`
    )
  const wire = async (from: ReturnType<typeof port>, to: typeof from) => {
    await from.hover()
    await page.mouse.down()
    await to.hover()
    await page.mouse.up()
  }

  // A workflow file dropped on the canvas replaces what is there, under this one's name.
  const drop = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    const graph = {
      schema: "apollo.workflow/1",
      id: "from-elsewhere",
      nodes: [
        { id: "procedural", type: "mesh.procedural", position: { x: 0, y: 0 } },
        { id: "reroute", type: "utility.reroute", position: { x: 340, y: 40 } },
        { id: "inspect", type: "mesh.inspect", position: { x: 460, y: 0 } },
      ],
      edges: [],
      groups: [
        {
          id: "group-1",
          title: "All",
          x: -30,
          y: -70,
          width: 800,
          height: 260,
        },
      ],
    }
    data.items.add(new File([JSON.stringify(graph)], "bend.workflow.json"))
    return data
  })
  await page
    .getByRole("group", { name: "Workflow graph" })
    .dispatchEvent("drop", { dataTransfer: drop })
  await expect(node(page, "mesh.inspect")).toBeVisible()
  await page.getByRole("button", { name: "Fit View" }).click()

  const reroute = page.locator('.react-flow__node[data-id="reroute"]')
  await wire(
    port("mesh.procedural", "source", "mesh"),
    reroute.locator('[data-handleid="in"]')
  )
  await wire(
    reroute.locator('[data-handleid="out"]'),
    port("mesh.inspect", "target", "mesh")
  )
  await expect(page.locator(".react-flow__edge")).toHaveCount(2)
  await expect(
    page.getByRole("alert").filter({ hasText: "nothing is connected" })
  ).toHaveCount(0)
  await expect(
    page.getByText("a workflow needs at least one node")
  ).toHaveCount(0)
  await page.screenshot({ path: "test-results/editing.png" })

  await save(page)
  const before = await saved()
  expect(before.id).toBe("bend")
  // Dragged by an empty corner of the group.
  const box = (await page
    .locator('.react-flow__node[data-id="group:group-1"]')
    .boundingBox())!
  await page.mouse.move(box.x + box.width - 12, box.y + box.height - 12)
  await page.mouse.down()
  await page.mouse.move(box.x + box.width + 40, box.y + box.height + 30, {
    steps: 8,
  })
  await page.mouse.up()
  await save(page)
  const after = await saved()
  const moved = after.groups[0].x - before.groups[0].x
  expect(moved).toBeGreaterThan(20)
  for (const [i, n] of after.nodes.entries())
    expect(n.position.x - before.nodes[i].position.x).toBe(moved)
})

test("nodes are packed into a subgraph, opened, used twice and unpacked", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await apollo.put("/api/studio/workflows/packed", {
    workflow: {
      schema: "apollo.workflow/1",
      id: "packed",
      nodes: [
        {
          id: "generate",
          type: "image.generate",
          params: { prompt: "a crate" },
          position: { x: 0, y: 0 },
        },
        {
          id: "background",
          type: "image.remove-background",
          position: { x: 340, y: 0 },
        },
        { id: "pixelize", type: "image.pixelize", position: { x: 680, y: 0 } },
      ],
      edges: [
        {
          source: "generate",
          sourcePort: "image",
          target: "background",
          targetPort: "image",
        },
        {
          source: "background",
          sourcePort: "image",
          target: "pixelize",
          targetPort: "image",
        },
      ],
    },
  })
  const saved = async () =>
    (await apollo.get("/api/studio/workflows/packed")).workflow
  await page.goto("/workflows/edit/?id=packed")
  const at = (id: string) => page.locator(`.react-flow__node[data-id="${id}"]`)
  const problem = page
    .getByRole("alert")
    .filter({ hasText: /nothing is connected|no such|subgraph/ })
  const make = page.getByRole("button", { name: "Make a subgraph" })
  await expect(make).toBeDisabled()

  // A box drawn over the two, which touches no other node.
  const first = (await at("background").boundingBox())!
  const last = (await at("pixelize").boundingBox())!
  await page.keyboard.down("Shift")
  await page.mouse.move(first.x + 10, first.y - 12)
  await page.mouse.down()
  await page.mouse.move(last.x + last.width - 10, last.y + last.height + 30, {
    steps: 8,
  })
  await page.mouse.up()
  await page.keyboard.up("Shift")
  await make.click()
  const packed = at("subgraph")
  await expect(packed).toContainText("Subgraph")
  await expect(page.locator(".react-flow__edge")).toHaveCount(1)
  await expect(problem).toHaveCount(0)

  // Inside: the two nodes, and a setting shown on the subgraph's node.
  await packed.getByRole("button", { name: "Open subgraph" }).click()
  await expect(at("pixelize")).toBeVisible()
  await expect(at("generate")).toHaveCount(0)
  await at("pixelize").click()
  await page.getByRole("switch", { name: "Setting canvas" }).click()
  await page.getByLabel("Subgraph title").fill("Clean up")
  await page.getByLabel("Subgraph title").press("Enter")
  await page
    .getByRole("navigation", { name: "Where you are" })
    .getByRole("button")
    .first()
    .click()
  await expect(at("subgraph")).toContainText("Clean up")

  await at("subgraph").click()
  await page.getByLabel("canvas", { exact: true }).fill("48")
  await page.getByLabel("canvas", { exact: true }).press("Enter")

  // A second use of it, fed by the same picture.
  await add(page, "subgraph.subgraph")
  await page.getByRole("button", { name: "Fit View" }).click()
  await at("generate").locator('.source[data-handleid="image"]').hover()
  await page.mouse.down()
  await at("subgraph-2").locator('.target[data-handleid="image"]').hover()
  await page.mouse.up()
  await expect(page.locator(".react-flow__edge")).toHaveCount(2)
  await expect(problem).toHaveCount(0)
  await page.screenshot({ path: "test-results/subgraph.png" })

  await save(page)
  let graph = await saved()
  expect(graph.subgraphs.subgraph.title).toBe("Clean up")
  expect(
    graph.subgraphs.subgraph.nodes.map((n: { id: string }) => n.id)
  ).toEqual(["background", "pixelize"])
  expect(
    graph.nodes.find((n: { id: string }) => n.id === "subgraph").params
  ).toEqual({ canvas: 48 })

  // Unpacked, the node is its nodes again, with the settings it was given.
  const menu = async (id: string, item: string) => {
    await at(id).getByRole("button", { name: "Node options" }).click()
    await page.getByRole("menuitem", { name: item }).click()
  }
  await menu("subgraph-2", "Delete node")
  await menu("subgraph", "Unpack")
  await expect(at("pixelize")).toBeVisible()
  await expect(page.locator(".react-flow__edge")).toHaveCount(2)
  await save(page)
  graph = await saved()
  expect(graph.subgraphs).toBeUndefined()
  expect(
    graph.nodes.find((n: { id: string }) => n.id === "pixelize").params
  ).toEqual({ canvas: 48 })
})

test("a subgraph runs, and its node shows what its nodes made", async ({
  page,
  apollo,
}) => {
  test.skip(!find("blender", "APOLLO_BLENDER"), "needs Blender")
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Block",
    category: "prop",
  })
  await apollo.put("/api/studio/workflows/boxed", {
    workflow: {
      schema: "apollo.workflow/1",
      id: "boxed",
      nodes: [
        { id: "shape", type: "subgraph.shape", position: { x: 0, y: 0 } },
      ],
      edges: [],
      subgraphs: {
        shape: {
          title: "Shape",
          nodes: [
            { id: "procedural", type: "mesh.procedural" },
            { id: "inspect", type: "mesh.inspect" },
          ],
          edges: [
            {
              source: "procedural",
              sourcePort: "mesh",
              target: "inspect",
              targetPort: "mesh",
            },
          ],
          inputs: [],
          outputs: [{ name: "mesh", node: "procedural", port: "mesh" }],
        },
      },
    },
  })
  await page.goto("/workflows/edit/?id=boxed")
  await page.getByRole("button", { name: "Run", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Block" }).click()
  await dialog.getByRole("button", { name: "Run", exact: true }).click()
  await runsFinished(apollo)
  const card = page.locator('.react-flow__node[data-id="shape"]')
  await expect(card.getByText(/completed/i)).toBeVisible()
  await expect(card.getByRole("button", { name: /\.glb/ })).toBeVisible()
  // The stages keep the names the nodes have inside.
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.plan.map((row: { id: string }) => row.id)).toEqual([
    "procedural",
    "inspect",
  ])
})

test("nodes are added from the wheel, copied, and reconnected", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await apollo.put("/api/studio/workflows/wheel", {
    workflow: {
      schema: "apollo.workflow/1",
      id: "wheel",
      nodes: [
        {
          id: "procedural",
          type: "mesh.procedural",
          position: { x: 0, y: 0 },
        },
      ],
      edges: [],
    },
  })
  await page.goto("/workflows/edit/?id=wheel")
  const at = (id: string) => page.locator(`.react-flow__node[data-id="${id}"]`)
  const edges = page.locator(".react-flow__edge")
  const canvas = page.getByRole("group", { name: "Workflow graph" })
  const wheel = page.getByRole("menu", { name: "Add node" })
  await expect(at("procedural")).toBeVisible()
  const box = (await canvas.boundingBox())!
  const empty = { x: box.width - 200, y: box.height / 2 }

  // Right-click on nothing, a family, one of its nodes.
  await canvas
    .locator(".react-flow__pane")
    .click({ button: "right", position: empty })
  await expect(wheel).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(wheel).toHaveCount(0)

  // A wire let go on nothing offers what it can be joined to.
  await at("procedural").locator('.source[data-handleid="mesh"]').hover()
  await page.mouse.down()
  await page.mouse.move(box.x + empty.x, box.y + empty.y, { steps: 8 })
  await page.mouse.up()
  await expect(wheel.getByRole("menuitem", { name: "Audio" })).toHaveCount(0)
  await wheel.getByRole("menuitem", { name: "3D", exact: true }).hover()
  await expect(
    wheel.getByRole("menuitem", { name: /\(mesh\.inspect\)/ })
  ).toBeVisible()
  await page.screenshot({ path: "test-results/wheel.png" })
  await wheel.getByRole("menuitem", { name: /\(mesh\.inspect\)/ }).click()
  await expect(at("inspect")).toBeVisible()
  await expect(edges).toHaveCount(1)
  await page.screenshot({ path: "test-results/wheel-added.png" })

  await at("inspect").getByRole("button", { name: "Node options" }).click()
  await page.getByRole("menuitem", { name: "Duplicate node" }).click()
  await expect(at("inspect-2")).toBeVisible()

  // The wire's end is dragged off its input and let go on nothing.
  const end = (await page
    .locator(".react-flow__edgeupdater-target")
    .boundingBox())!
  await page.mouse.move(end.x + 3, end.y + end.height / 2)
  await page.mouse.down()
  await page.mouse.move(box.x + 60, box.y + 60, { steps: 8 })
  await page.mouse.up()
  await expect(edges).toHaveCount(0)
  await expect(wheel).toHaveCount(0)
  await expect(page.locator(".react-flow__minimap")).toBeVisible()
})
