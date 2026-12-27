// Every language is checked against English: no unknown keys, same placeholders. A missing
// string falls back to English, so it is reported without failing. The template's strings are
// in packages/i18n, the app's own in app-locales/.
import { existsSync, readdirSync, readFileSync } from "node:fs"

const root = new URL("../packages/i18n/src/locales/", import.meta.url)
const appRoot = new URL("../apps/web/app-locales/", import.meta.url)
const flat = (node, prefix = "") =>
  Object.entries(node).flatMap(([key, value]) =>
    typeof value === "string"
      ? [[prefix + key, value]]
      : flat(value, `${prefix}${key}.`)
  )
const json = (url) => JSON.parse(readFileSync(url))
const read = (language) =>
  new Map(
    readdirSync(new URL(`${language}/`, root))
      .filter((file) => file.endsWith(".json"))
      .flatMap((file) =>
        flat(json(new URL(`${language}/${file}`, root)), `${file.slice(0, -5)}:`)
      )
  )
/** An app file holds every namespace: { "nav": { ... } }. */
const readApp = (language) => {
  const file = new URL(`${language}.json`, appRoot)
  if (!existsSync(file)) return new Map()
  return new Map(
    Object.entries(json(file)).flatMap(([ns, bundle]) => flat(bundle, `${ns}:`))
  )
}
const plural = /_(zero|one|two|few|many|other)$/
const marks = (text) =>
  [...new Set(text.match(/\{\{[^}]+\}\}|<\/?\w+\/?>/g))].sort().join(" ")

const problems = []
let missing = 0

function check(label, translated, english) {
  const forms = new Map(
    [...english].map(([key, text]) => [key.replace(plural, ""), marks(text)])
  )
  for (const [key, text] of translated) {
    const expected = forms.get(key.replace(plural, ""))
    if (expected === undefined) problems.push(`${label} ${key}: not in en`)
    // A plural form may leave the number out ("one file").
    else if (!plural.test(key) && marks(text) !== expected)
      problems.push(`${label} ${key}: has "${marks(text)}", en has "${expected}"`)
  }
}

const languages = readdirSync(root)
const english = read("en")
const appEnglish = readApp("en")
// What the app's translations are checked against: its own wording wins.
const merged = new Map([...english, ...appEnglish])
const appIndex = readFileSync(new URL("index.ts", appRoot), "utf8")

for (const file of readdirSync(appRoot).filter((f) => f.endsWith(".json"))) {
  const language = file.slice(0, -5)
  if (!languages.includes(language))
    problems.push(`app-locales/${file}: not a language in locales/`)
  else if (language !== "en" && !appIndex.includes(`import("./${file}")`))
    problems.push(`app-locales/${file}: not listed in app-locales/index.ts`)
}

// A file that index.ts doesn't import is never shown.
for (const language of languages) {
  const index = readFileSync(new URL(`${language}/index.ts`, root), "utf8")
  for (const file of readdirSync(new URL(`${language}/`, root)))
    if (file.endsWith(".json") && !index.includes(`"./${file}"`))
      problems.push(`${language}/${file}: not imported by ${language}/index.ts`)
}

for (const language of languages.filter((name) => name !== "en")) {
  const template = read(language)
  const app = readApp(language)
  check(language, template, english)
  check(`app ${language}`, app, merged)
  for (const key of merged.keys())
    if (!plural.test(key) && !template.has(key) && !app.has(key)) missing++
}
if (problems.length) {
  console.error(problems.join("\n"))
  process.exit(1)
}
console.log(`translations are consistent; ${missing} strings fall back to English`)
