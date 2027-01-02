/**
 * The plugin in docs/examples/engine-plugin, installed into a running Apollo: a node, a model,
 * a workflow, a page, a dashboard card and a replaced page, and it hears a run end.
 */
import { execFileSync } from "node:child_process"
import fs from "node:fs"
import path from "node:path"

import { runsFinished } from "../support/game"
import { REPO } from "../support/server"
import { expect, test } from "../support/test"

test("the example plugin adds to a running app", async ({ page, apollo }) => {
  const plugin = path.join(apollo.home, "words")
  fs.cpSync(path.join(REPO, "docs/examples/engine-plugin"), plugin, { recursive: true })
  fs.rmSync(path.join(plugin, "web/dist"), { recursive: true, force: true })
  execFileSync(process.execPath, [path.join(REPO, "scripts/build-plugin.mjs"), plugin], { cwd: REPO })
  const git = (...args: string[]) =>
    execFileSync("git", ["-C", plugin, "-c", "user.name=t", "-c", "user.email=t@example.com", ...args], {
      env: { ...process.env, HOME: apollo.home, USERPROFILE: apollo.home },
    })
  git("init", "--quiet")
  git("add", "-A", "-f")
  git("commit", "--quiet", "-m", "v1")
  git("tag", "v1")
  const plan = await apollo.post("/api/plugins/inspect", { address: plugin, ref: "v1" })
  await apollo.post("/api/plugins", { hash: plan.hash })

  try {
    // Page, menu entry, dashboard card and replaced page.
    await page.goto("/")
    await expect(page.getByText("Words plugin is on.")).toBeVisible()
    await page.getByRole("link", { name: "Words" }).click()
    await expect(page.getByText("No run has ended yet.")).toBeVisible()
    await page.goto("/quick-tasks/")
    await expect(page.getByText("Quick tasks, as the words plugin shows them.")).toBeVisible()

    // Model.
    await page.goto("/tools/")
    await expect(page.getByText("Mirror (example)").first()).toBeVisible()

    // Workflow template and its nodes, run on an asset.
    const template = await apollo.get("/api/studio/workflow-templates/words-say")
    await apollo.put("/api/studio/workflows/said", {
      new: true,
      workflow: { ...(template.workflow ?? template.graph ?? template), id: "said" },
    })
    await page.goto("/workflows/edit/?id=said")
    await expect(page.locator(".react-flow__node")).toHaveCount(2)
    const asset = await apollo.post("/api/studio/assets", { name: "Said", brief: "words" })
    await apollo.post("/api/studio/workflows/said/run", { asset_id: asset.id, inputs: {} })
    await runsFinished(apollo)

    // It heard the run end.
    await expect
      .poll(async () => (await apollo.get("/api/plugins/words/runs")).join())
      .toContain("run.completed")
  } finally {
    await apollo.api.delete("/api/plugins/words")
  }
})
