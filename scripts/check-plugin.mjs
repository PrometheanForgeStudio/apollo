/**
 * Type-checks a plugin's web code as the app's own: `pnpm check-plugin <plugin folder>`.
 * `build-plugin` only bundles it, so a wrong type would ship.
 *
 * The app's compiler reads a copy of `web/src/` inside `apps/web`, where the plugin's
 * imports resolve as they do once the app runs it.
 */
import { spawnSync } from "node:child_process"
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..")
const WEB = path.join(ROOT, "apps/web")

const [folder] = process.argv.slice(2)
if (!folder) {
  console.error("Usage: pnpm check-plugin <plugin folder>")
  process.exit(1)
}
// `pnpm` runs here: a folder is meant from where it was typed.
const source = path.resolve(process.env.INIT_CWD ?? "", folder, "web/src")
if (!fs.existsSync(source)) {
  console.error(`There is no ${source}`)
  process.exit(1)
}

const copy = fs.mkdtempSync(path.join(WEB, "plugin-check-"))
// A plugin's `@workspace/plugin-sdk` is `window.PluginSDK`, which no file exports by name.
const SDK_MEMBERS = [
  "version",
  "components",
  "toast",
  "useLanguage",
  "usePluginName",
  "useText",
  "fetch",
  "register",
  "share",
  "require",
]
let failed = true
try {
  fs.cpSync(source, copy, { recursive: true })
  fs.writeFileSync(
    path.join(copy, "plugin-sdk.d.ts"),
    [
      'declare module "@workspace/plugin-sdk" {',
      '  type SDK = import("@workspace/plugin-sdk/sdk").PluginSDK',
      ...SDK_MEMBERS.map(
        (name) => `  const _${name}: SDK["${name}"]\n  export { _${name} as ${name} }`
      ),
      "}",
      "",
    ].join("\n")
  )
  fs.writeFileSync(
    path.join(copy, "tsconfig.json"),
    JSON.stringify({
      extends: "../tsconfig.json",
      compilerOptions: { noEmit: true, incremental: false },
      include: ["../next-env.d.ts", "**/*.ts", "**/*.tsx"],
      exclude: [],
    })
  )
  const run = spawnSync(
    "pnpm",
    ["exec", "tsc", "-p", path.join(path.basename(copy), "tsconfig.json")],
    { cwd: WEB, stdio: "inherit", shell: process.platform === "win32" }
  )
  failed = run.status !== 0
} finally {
  fs.rmSync(copy, { recursive: true, force: true })
}
if (failed) process.exit(1)
console.log("The plugin's web code passes")
