// The editor's own strings: every language has known keys and the same placeholders as English.
// `pnpm check:i18n` reads only the template's and the app's.
//   node --test packages/flow-editor/test/locales.test.mjs
import assert from "node:assert/strict"
import { readdirSync, readFileSync } from "node:fs"
import { test } from "node:test"

const folder = new URL("../src/locales/", import.meta.url)
const flat = (node, prefix = "") =>
  Object.entries(node).flatMap(([key, value]) =>
    typeof value === "string"
      ? [[prefix + key, value]]
      : flat(value, `${prefix}${key}.`)
  )
const read = (file) => flat(JSON.parse(readFileSync(new URL(file, folder))))
const plural = /_(zero|one|two|few|many|other)$/
const marks = (text) => (text.match(/\{\{[^}]+\}\}/g) ?? []).sort().join()
const english = new Map(
  read("en.json").map(([key, text]) => [key.replace(plural, ""), marks(text)])
)

for (const file of readdirSync(folder))
  test(file, () => {
    const strings = read(file)
    const keys = new Set(strings.map(([key]) => key.replace(plural, "")))
    assert.deepEqual([...english.keys()].filter((k) => !keys.has(k)), [])
    for (const [key, text] of strings) {
      assert.ok(english.has(key.replace(plural, "")), `${key} is not in English`)
      if (!plural.test(key))
        assert.equal(marks(text), english.get(key.replace(plural, "")), key)
    }
  })
