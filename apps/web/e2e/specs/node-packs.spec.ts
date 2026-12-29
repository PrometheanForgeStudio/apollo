/** A custom node pack: listed, approved by the person, put in a workflow and run. */
import fs from "node:fs"
import path from "node:path"

import { runsFinished } from "../support/game"
import { expect, test } from "../support/test"

const PACK = `import apollo


class Words(apollo.Node):
    INPUT_TYPES = {"required": {"text": ("STRING", {"default": "a b c"})}}
    RETURN_TYPES = ("WORDS",)

    def run(self, text):
        return (text.split(),)


class Picture(apollo.Node):
    INPUT_TYPES = {"required": {"words": ("WORDS",)}}
    RETURN_TYPES = ("IMAGE",)

    def run(self, words):
        out = self.work_dir / "out.ppm"
        out.write_text("P3 1 1 255 %d 0 0" % len(words))
        return (out,)
`

test("a pack is approved on the Workflows page, then its nodes run", async ({
  page,
  apollo,
}) => {
  const folder = path.join(apollo.home, "apollo", "nodes", "words")
  fs.mkdirSync(folder, { recursive: true })
  fs.writeFileSync(path.join(folder, "nodes.py"), PACK)

  await page.goto("/workflows/")
  await expect(page.getByText("Not approved")).toBeVisible()
  await page.getByRole("button", { name: "Approve", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog).toContainText("nodes.py")
  await dialog.getByRole("button", { name: "Approve", exact: true }).click()
  await expect(page.getByText("Approved", { exact: true })).toBeVisible()

  await apollo.put("/api/studio/workflows/words", {
    new: true,
    workflow: {
      schema: "apollo.workflow/1",
      id: "words",
      nodes: [
        { id: "words", type: "custom.words.Words", position: { x: 0, y: 0 } },
        { id: "picture", type: "custom.words.Picture", position: { x: 360, y: 0 } },
      ],
      edges: [
        { source: "words", sourcePort: "words", target: "picture", targetPort: "words" },
      ],
    },
  })
  await page.goto("/workflows/edit/?id=words")
  await expect(page.locator(".react-flow__node")).toHaveCount(2)
  await expect(page.locator(".react-flow__edge")).toHaveCount(1)

  const asset = await apollo.post("/api/studio/assets", { name: "Word picture", brief: "words" })
  await apollo.post("/api/studio/workflows/words/run", { asset_id: asset.id, inputs: {} })
  await runsFinished(apollo)
  const made = await apollo.get(`/api/studio/assets/${asset.id}/versions/v0001`)
  expect(made.status, made.error).toBe("completed")
  expect(Object.keys(made.artifacts)).toEqual(["words:picture.image"])
  await page.screenshot({ path: test.info().outputPath("editor.png") })
})
