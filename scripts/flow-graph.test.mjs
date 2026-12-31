// The pure parts of packages/flow. Node strips the types itself.
//   node --test scripts/flow-graph.test.mjs
import assert from "node:assert/strict"
import { test } from "node:test"

import { arrange, copy, paste, reaches } from "../packages/flow/src/graph.ts"

const links = [
  { source: "a", target: "b", port: "x" },
  { source: "b", target: "c", port: "y" },
]
const nodes = ["a", "b", "c", "d"].map((id) => ({ id, position: { x: 0, y: 0 } }))

test("reaches follows links one way, around circles too", () => {
  assert.equal(reaches(links, "a", "c"), true)
  assert.equal(reaches(links, "c", "a"), false)
  assert.equal(reaches(links, "d", "d"), true)
  assert.equal(reaches([...links, { source: "c", target: "a" }], "a", "d"), false)
})

test("arrange puts each step in its own column and wraps after three", () => {
  const chain = [...links, { source: "c", target: "d" }]
  const placed = arrange(nodes, chain, new Map([["a", 500]]))
  assert.deepEqual(
    placed.map((n) => n.position),
    [
      { x: 0, y: 0 },
      { x: 330, y: 0 },
      { x: 660, y: 0 },
      { x: 0, y: 600 }, // under the tallest column above: 500 + 40 + 60
    ]
  )
})

test("copy takes the links between the picked, paste gives new ids", () => {
  const clip = copy(nodes, links, ["a", "b"])
  assert.deepEqual(clip.links, [links[0]])
  const pasted = paste(clip, ["a", "b", "c", "a-2"])
  assert.deepEqual(
    pasted.nodes.map((n) => [n.id, n.position.x]),
    [["a-3", 40], ["b-2", 40]]
  )
  assert.deepEqual(pasted.links, [{ source: "a-3", target: "b-2", port: "x" }])
  assert.equal(nodes[0].id, "a")
})
