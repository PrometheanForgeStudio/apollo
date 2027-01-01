import assert from "node:assert/strict"
import test from "node:test"

import {
  extensionsAt,
  getState,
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
