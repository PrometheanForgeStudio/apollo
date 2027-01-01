/** An installed plugin adds to the workflow editor: a button, a menu entry, a body and a field. */
import { execFileSync } from "node:child_process"
import fs from "node:fs"
import path from "node:path"

import { expect, test } from "../support/test"

// As a plugin's script may be written without a build (docs/PLUGIN_SDK.md).
const SCRIPT = `
const { React, register } = window.PluginSDK
const h = React.createElement
const said = (text) => { document.title = document.title + " | " + text }

register("editor-kit", (plugin) => {
  plugin.extend("editor.toolbar", { title: "Count nodes", run: (graph) => said("nodes " + graph.nodes.length) })
  plugin.extend("editor.node.menu", {
    title: "Write hello",
    types: ["text.value"],
    run: (node) => node.setParam("text", "hello"),
  })
  plugin.extend("editor.node.menu", { title: "Break", run: () => { throw new Error("broken on purpose") } })
  plugin.extend("editor.node.body", {
    type: "text.value",
    component: ({ node }) => h("p", null, "Letters: " + String(node.params.text || "").length),
  })
  plugin.extend("editor.node.widget", {
    type: "text.value",
    param: "text",
    component: ({ id, value, onChange }) =>
      h("input", { id, "aria-label": "Own field", value: value || "", onChange: (e) => onChange(e.target.value) }),
  })
  plugin.extend("editor.events", { on: (event) => said(event.type) })
})
`

test("a plugin adds to the workflow editor", async ({ page, apollo }) => {
  const repo = path.join(apollo.home, "editor-kit")
  fs.mkdirSync(path.join(repo, "web"), { recursive: true })
  fs.writeFileSync(path.join(repo, "web", "index.js"), SCRIPT)
  fs.writeFileSync(
    path.join(repo, "plugin.json"),
    JSON.stringify({
      name: "editor-kit",
      title: "Editor kit",
      version: "1.0.0",
      web: { script: "web/index.js" },
    })
  )
  const git = (...args: string[]) =>
    execFileSync(
      "git",
      [
        "-C",
        repo,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        ...args,
      ],
      {
        env: { ...process.env, HOME: apollo.home, USERPROFILE: apollo.home },
      }
    )
  git("init", "--quiet")
  git("add", "-A")
  git("commit", "--quiet", "-m", "v1")
  git("tag", "v1")
  const plan = await apollo.post("/api/plugins/inspect", {
    address: repo,
    ref: "v1",
  })
  await apollo.post("/api/plugins", { hash: plan.hash })

  await apollo.put("/api/studio/workflows/greeting", {
    new: true,
    workflow: {
      schema: "apollo.workflow/1",
      id: "greeting",
      nodes: [{ id: "text", type: "text.value", position: { x: 0, y: 0 } }],
      edges: [],
    },
  })
  await page.goto("/workflows/edit/?id=greeting")
  const node = page.locator(".react-flow__node")
  await expect(node.getByText("Letters: 0")).toBeVisible()

  await page.getByRole("button", { name: "Count nodes" }).click()
  await expect(page).toHaveTitle(/nodes 1/)

  await node.getByRole("button", { name: "Node options" }).click()
  await page.getByRole("menuitem", { name: "Write hello" }).click()
  await expect(node.getByLabel("Own field")).toHaveValue("hello")
  await expect(node.getByText("Letters: 5")).toBeVisible()

  await node.getByLabel("Own field").fill("hi")
  await expect(node.getByText("Letters: 2")).toBeVisible()

  await node.getByRole("button", { name: "Node options" }).click()
  await page.getByRole("menuitem", { name: "Duplicate" }).click()
  await expect(node).toHaveCount(2)
  await expect(page).toHaveTitle(/added/)

  // One that throws says so, and the editor goes on.
  await node.first().getByRole("button", { name: "Node options" }).click()
  await page.getByRole("menuitem", { name: "Break" }).click()
  await expect(page.getByText("broken on purpose")).toBeVisible()
  await expect(node).toHaveCount(2)

  const [installed] = await apollo.get("/api/plugins")
  expect(
    (await apollo.api.delete(`/api/plugins/${installed.name}`)).ok()
  ).toBeTruthy()
})
