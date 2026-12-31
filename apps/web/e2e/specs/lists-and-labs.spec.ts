/** A list run one item at a time, comments, favourite nodes, and the one-task screens. */
import path from "node:path"

import { runsFinished } from "../support/game"
import { expect, test } from "../support/test"

// 8 by 8, one colour.
const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGNocPiPFTEMLQkAio1vwV1LHQoAAAAASUVORK5CYII=",
  "base64"
)

test("a list is run one item at a time, or one item is taken", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  const asset = await apollo.post("/api/studio/assets", {
    name: "Normals",
    category: "texture",
  })
  const uploaded = await (
    await apollo.api.put("/api/studio/uploads?name=a.png", { data: PIXEL })
  ).json()
  const picture = (id: string, y: number) => ({
    id,
    type: "file.picture",
    params: { path: uploaded.path },
    position: { x: 0, y },
  })
  await apollo.put("/api/studio/workflows/each", {
    workflow: {
      schema: "apollo.workflow/1",
      id: "each",
      nodes: [
        picture("a", 0),
        picture("b", 300),
        { id: "both", type: "list.make", position: { x: 360, y: 100 } },
        {
          id: "flip",
          type: "image.normal-convert",
          position: { x: 760, y: 100 },
        },
      ],
      edges: [
        {
          source: "a",
          sourcePort: "image",
          target: "both",
          targetPort: "item_1",
        },
        {
          source: "b",
          sourcePort: "image",
          target: "both",
          targetPort: "item_2",
        },
      ],
    },
  })
  await page.goto("/workflows/edit/?id=each")
  const at = (id: string) => page.locator(`.react-flow__node[data-id="${id}"]`)
  await at("both").locator('.source[data-handleid="list"]').hover()
  await page.mouse.down()
  await at("flip").locator('.target[data-handleid="image"]').hover()
  await page.mouse.up()

  const chip = page.getByRole("combobox", { name: "Items of the list" })
  await expect(chip).toHaveValue("all")
  await expect(at("flip")).toContainText("Runs once for each item of image")
  await chip.selectOption("2")
  await expect(at("flip")).not.toContainText("Runs once for each item")
  await chip.selectOption("all")
  await page.screenshot({ path: path.join("test-results", "each.png") })

  await page.getByRole("button", { name: "Save" }).click()
  await expect(page.getByRole("button", { name: "Save" })).toBeDisabled()
  await page.reload()
  await expect(chip).toHaveValue("all")

  await page.getByRole("button", { name: "Run", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asset").click()
  await page.getByRole("option", { name: "Normals" }).click()
  await dialog.getByRole("button", { name: "Run", exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`asset=${asset.id}`))
  await runsFinished(apollo)
  await expect(at("flip")).toContainText("completed")
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.stages.flip.metadata.items).toBe(2)
})

test("a comment is answered and resolved, and a node is kept as a favourite", async ({
  page,
  apollo,
}) => {
  await apollo.newGame()
  await apollo.put("/api/studio/workflows/notes", {
    workflow: {
      schema: "apollo.workflow/1",
      id: "notes",
      nodes: [
        {
          id: "say",
          type: "utility.comment",
          params: { text: "Too dark?" },
          position: { x: 0, y: 0 },
        },
      ],
      edges: [],
    },
  })
  await page.goto("/workflows/edit/?id=notes")
  const card = page.locator('.react-flow__node[data-id="say"]')
  await card.getByLabel("Reply").fill("A little")
  await card.getByLabel("Reply").press("Enter")
  await expect(card).toContainText("A little")
  await card.getByRole("button", { name: "Resolve" }).click()
  await expect(card.getByRole("button", { name: "Reopen" })).toBeVisible()
  await page.screenshot({ path: path.join("test-results", "comment.png") })

  await page.getByRole("button", { name: "Add node" }).click()
  const picker = page.getByRole("dialog")
  await picker.getByLabel("Search nodes").fill("mesh.inspect")
  await picker.getByRole("button", { name: /^Favourite/ }).click()
  await picker.getByLabel("Search nodes").fill("")
  await expect(picker.getByText("Favourites", { exact: true })).toBeVisible()
})

test("a lab asks its questions on a phone", async ({ page, apollo }) => {
  await apollo.newGame()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/quick-tasks/")
  await page.getByRole("button", { name: "Four-panel comic page" }).click()
  const make = page.getByRole("button", { name: "Make it" })
  await expect(make).toBeDisabled()
  await page.getByLabel("Story").fill("A baker finds a dragon in the oven.")
  await expect(make).toBeEnabled()
  await page.screenshot({ path: path.join("test-results", "lab.png") })
  await make.click()
  await expect(page.getByRole("status")).toContainText("It has started")
})
