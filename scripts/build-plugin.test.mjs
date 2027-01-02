import assert from "node:assert/strict"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"

import postcss from "postcss"

import { buildPlugin, scope } from "./build-plugin.mjs"

const mine = '[data-plugin="x"]'
const where = `:where(${mine}, ${mine} *)`
const scoped = async (css) =>
  (await postcss([scope("x")]).process(css, { from: undefined })).css

test("every rule is of the plugin alone", async () => {
  for (const [from, to] of [
    [".a{}", `.a${where}{}`],
    [".a .b > .c:hover{}", `.a .b > .c:hover${where}{}`],
    [".a::before{}", `.a${where}::before{}`],
    ["*, ::before{}", `*${where}, ${where}::before{}`],
    ["body{}", `body${where}{}`],
    [":root{}", `${mine}{}`],
    ["@media (x){.a{}}", `@media (x){.a${where}{}}`],
    [".a{&:hover{}}", `.a${where}{&:hover{}}`],
    ["@keyframes k{from{}to{}}", "@keyframes k{from{}to{}}"],
  ])
    assert.equal(await scoped(from), to, from)
})

const folderWith = (source) => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "plugin-"))
  fs.mkdirSync(path.join(folder, "web/src"), { recursive: true })
  fs.writeFileSync(path.join(folder, "plugin.json"), '{"name":"x"}')
  fs.writeFileSync(path.join(folder, "web/src/index.tsx"), source)
  return folder
}

test("a plugin gets the app's React and only its own classes", async () => {
  const folder = folderWith(`
    import { register } from "@workspace/plugin-sdk"
    import { Button } from "@workspace/ui/components/button"
    register("x", (p) => p.slot("header", () => <Button className="rotate-3">Go</Button>))
  `)
  await buildPlugin(folder)
  const js = fs.readFileSync(path.join(folder, "web/dist/index.js"), "utf8")
  const css = fs.readFileSync(path.join(folder, "web/dist/index.css"), "utf8")
  assert.match(js, /window\.PluginSDK\.jsxRuntime/)
  assert.ok(js.length < 5000, "React is not in it")
  assert.ok(css.includes(".rotate-3:where("))
  assert.ok(!css.includes(".flex"), "none of the app's classes")
})

test("the app's own modules are asked for by name", async () => {
  const folder = folderWith(`
    import Link from "next/link"
    import { useShell } from "@workspace/app-shell/shell"
    import { voices } from "@acme/voices"
    console.log(Link, useShell, voices)
  `)
  fs.writeFileSync(
    path.join(folder, "plugin.json"),
    '{"name":"x","web":{"shared":["@acme/voices"]}}'
  )
  await buildPlugin(folder)
  const js = fs.readFileSync(path.join(folder, "web/dist/index.js"), "utf8")
  for (const name of ["next/link", "@workspace/app-shell/shell", "@acme/voices"])
    assert.ok(js.includes(`PluginSDK.require("${name}")`), name)
  assert.ok(js.length < 5000, "none of them is in it")
})

test("what the app does not share is refused", async () => {
  const folder = folderWith('import "@workspace/app-shell/app-sidebar"')
  await assert.rejects(buildPlugin(folder), /does not share/)
})

test("the app shares what the build kit thinks it does", () => {
  const root = new URL("../packages/", import.meta.url)
  const read = (file) => fs.readFileSync(new URL(file, root), "utf8")
  const names = JSON.parse(read("plugin-sdk/src/shared.json"))
  const app = read("app-shell/src/shared-modules.ts")
  assert.deepEqual(
    [...app.matchAll(/^  "([^"]+)": /gm)].map((found) => found[1]),
    names
  )
  for (const name of names)
    assert.ok(app.includes(`from "${name}"`), `${name} is imported`)
})
