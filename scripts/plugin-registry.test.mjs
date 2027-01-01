import assert from "node:assert/strict"
import test from "node:test"

import {
  extensionsAt,
  getState,
  isPluginPath,
  list,
  register,
} from "../packages/plugin-sdk/src/registry.ts"

const plugin = (name, hash = "1") => ({
  name,
  title: name,
  hash,
  script: "web/index.js",
  style: null,
  replaces: [],
})
const at = (point) => extensionsAt(point, getState().registered)

test("a point holds what plugins added, and loses it with the plugin", () => {
  list([plugin("a"), plugin("b")])
  register("a", (p) => {
    p.extend("menu", 1)
    p.extend("other", 2)
  })
  register("b", (p) => p.extend("menu", 3))
  assert.deepEqual(at("menu"), [
    { plugin: "a", item: 1 },
    { plugin: "b", item: 3 },
  ])
  assert.deepEqual(at("none"), [])

  list([plugin("a", "2"), plugin("b")]) // `a` changed: its script runs again
  assert.deepEqual(at("menu"), [{ plugin: "b", item: 3 }])
  list([])
  assert.deepEqual(at("menu"), [])
})

test("a plugin's strings are gathered by language", () => {
  list([plugin("a")])
  register("a", (p) => {
    p.translations({ en: { Hello: "Hello" } })
    p.translations({ de: { Hello: "Hallo" } })
  })
  assert.deepEqual(getState().registered.get("a").translations, {
    en: { Hello: "Hello" },
    de: { Hello: "Hallo" },
  })
  list([])
})

test("a menu entry leads to a page, or to an address the plugin replaces", () => {
  list([{ ...plugin("a"), replaces: ["/runs/"] }])
  assert.ok(isPluginPath("/runs"))
  assert.ok(isPluginPath("/runs/"))
  assert.ok(!isPluginPath("/run/"))

  register("a", (p) => p.menu({ path: "/runs/", title: "Runs" }))
  assert.equal(getState().registered.get("a").menu.length, 1)
  list([{ ...plugin("a", "2"), replaces: [] }])
  register("a", (p) => p.menu({ path: "/runs/", title: "Runs" })) // refused
  assert.equal(getState().registered.get("a"), undefined)
  list([])
})
