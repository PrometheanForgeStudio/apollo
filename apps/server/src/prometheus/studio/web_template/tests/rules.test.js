import assert from "node:assert/strict"
import { test } from "node:test"

import { turn } from "../src/rules.js"

test("the box turns and wraps round", () => {
  assert.equal(turn(0, 1), 1)
  assert.ok(turn(Math.PI * 2, 0.5) < 1)
})
