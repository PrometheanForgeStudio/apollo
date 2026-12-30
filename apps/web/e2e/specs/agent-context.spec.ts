/** The agent beside a page: what it is told is on screen, and what `@` names. */
import { approve, expect, send, test } from "../support/test"

const graph = (label: string) => ({
  schema: "apollo.workflow/1",
  label,
  inputs: { model: {} },
  nodes: [
    { id: "source", type: "file.mesh", params: { path: { input: "model" } } },
  ],
  edges: [],
})

test("the agent beside a workflow changes it, and another can be named", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await apollo.put("/api/studio/workflows/tidy", {
    workflow: graph("Tidy"),
    new: true,
  })
  await apollo.put("/api/studio/workflows/other", {
    workflow: graph("Other one"),
    new: true,
  })
  await apollo.script("edit", [
    { tool: "edit_workflow", args: { workflow_id: "tidy", label: "Tidier" } },
    { say: "Renamed." },
  ])

  await page.goto("/workflows/edit/?id=tidy")
  await page.getByRole("button", { name: "Open the assistant panel" }).click()
  const chip = page.getByRole("button", { name: "Stop sending Workflow: Tidy" })
  await expect(chip).toBeVisible()

  // An edit not yet saved is saved before the agent hears of it.
  await page.getByRole("button", { name: "Add node" }).click()
  const picker = page.getByRole("dialog")
  await picker.getByLabel("Search nodes").fill("mesh.inspect")
  await picker
    .getByRole("button")
    .filter({ has: page.getByText("mesh.inspect", { exact: true }) })
    .click()

  const box = page.getByRole("textbox", { name: "Message" })
  await box.pressSequentially("Rename it like @oth")
  await expect(page.getByRole("option", { name: /Other one/ })).toBeVisible()
  await box.press("Enter")
  await expect(box).toHaveValue("Rename it like @other ")
  await box.pressSequentially("[[edit]]")
  await page.getByRole("button", { name: "Send", exact: true }).click()

  const log = page.getByRole("log")
  await expect(log).toContainText("@editing/tidy")
  await expect(log).toContainText("@other")
  await approve(page, "edit_workflow")
  await expect(log).toContainText("Renamed.")
  await expect(page.getByRole("heading", { name: "Tidier" })).toBeVisible()
  const saved = await apollo.get("/api/studio/workflows/tidy")
  expect(saved.workflow.nodes.map((n: { type: string }) => n.type)).toContain(
    "mesh.inspect"
  )

  // Another workflow in the same tab opens afresh, and is what the agent is told of.
  await page.getByRole("button", { name: "All workflows" }).click()
  await page
    .getByRole("link", { name: /Other one/ })
    .first()
    .click()
  await expect(page.getByRole("heading", { name: "Other one" })).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Stop sending Workflow: Other one" })
  ).toBeVisible()

  // Elsewhere it is the page, which can be left out.
  await page.getByRole("button", { name: "All workflows" }).click()
  await page
    .getByRole("button", { name: "Stop sending Page: /workflows/" })
    .click()
  await expect(
    page.getByRole("button", { name: "Add this page" })
  ).toBeVisible()
  await apollo.script("plain", [{ say: "Nothing attached." }])
  await send(page, "Hello [[plain]]")
  await expect(log).toContainText("Nothing attached.")
  await expect(log).not.toContainText("@page/")
})

test("an open asset workflow takes what was saved from outside", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Jar",
    category: "prop",
  })
  const url = `/api/studio/assets/${asset.id}/workflow`
  const { revision } = await apollo.put(url, { workflow: graph("Jar") })
  await page.goto(`/workflows/edit/?asset=${asset.id}`)
  const nodes = page.locator(".react-flow__node")
  await expect(nodes).toHaveCount(1)

  const next = graph("Jar")
  next.nodes.push({
    id: "second",
    type: "file.mesh",
    params: { path: { input: "model" } },
  })
  await apollo.put(url, { workflow: next, revision })
  await expect(nodes).toHaveCount(2)
})

test("a save over someone else's asks which graph stays", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const url = "/api/studio/workflows/contested"
  await apollo.put(url, { workflow: graph("Contested"), new: true })
  await page.goto("/workflows/edit/?id=contested")
  const nodes = page.locator(".react-flow__node")
  await expect(nodes).toHaveCount(1)

  const choice = page.getByRole("dialog", {
    name: "The saved workflow has changed",
  })
  /** Edit here, then save a label from outside. */
  const clash = async (label: string) => {
    // Its type, which is no control: the middle of a card is a setting.
    await nodes.first().getByText("file.mesh", { exact: true }).click()
    await page.keyboard.press("Control+m")
    const { revision, workflow } = await apollo.get(url)
    await apollo.put(url, { workflow: { ...workflow, label }, revision })
    await page.getByRole("button", { name: "Save", exact: true }).click()
    await expect(choice).toBeVisible()
    expect((await apollo.get(url)).workflow.label).toBe(label)
  }

  await clash("Theirs")
  await page.getByRole("button", { name: "Load the saved one" }).click()
  await expect(choice).toBeHidden()
  await expect(nodes.first()).not.toContainText("Muted")

  await clash("Theirs again")
  await page.getByRole("button", { name: "Replace it with mine" }).click()
  await expect(choice).toBeHidden()
  const kept = (await apollo.get(url)).workflow
  expect(kept.nodes[0].mode).toBe("mute")
  expect(kept.label).not.toBe("Theirs again")
})
