/**
 * Builds a plugin's web code: `pnpm build-plugin <plugin folder>`.
 *
 *   web/src/index.tsx   (or .ts, .jsx, .js)  ->  web/dist/index.js
 *   web/src/styles.css  (optional) and the classes used in web/src/  ->  web/dist/index.css
 *
 * A plugin imports as the app does (`react`, `@workspace/ui/components/...`), and gets the
 * app's own copies from `window.PluginSDK`, with `register` and the rest from
 * `@workspace/plugin-sdk`. `plugin-sdk/shared.json` lists what else the app shares. Every CSS
 * rule is scoped to the plugin.
 *
 * Commit what it writes: the app installs a plugin's files and builds nothing.
 */
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

import tailwind from "@tailwindcss/postcss"
import * as esbuild from "esbuild"
import postcss from "postcss"
import selectorParser from "postcss-selector-parser"

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..")
const UI = path.join(ROOT, "packages/ui")

/** The modules the app shares, which a script asks it for by name. */
const SHARED = JSON.parse(
  fs.readFileSync(path.join(ROOT, "packages/plugin-sdk/src/shared.json"), "utf8")
)

const FROM_APP = {
  react: "window.PluginSDK.React",
  "react/jsx-runtime": "window.PluginSDK.jsxRuntime",
  "react-dom": "window.PluginSDK.ReactDOM",
  "@workspace/plugin-sdk": "window.PluginSDK",
  "@workspace/ui/components/toast": "{ toast: window.PluginSDK.toast }",
}

/** `more` is what the manifest's `web.shared` names: what apps and other plugins share. */
function fromApp(more) {
  const shared = new Set([...SHARED, ...more])
  return {
    name: "from-app",
    setup(build) {
      build.onResolve({ filter: /.*/ }, (args) => {
        if (args.path in FROM_APP || shared.has(args.path))
          return { path: args.path, namespace: "app" }
        if (/^@workspace\//.test(args.path))
          return { errors: [{ text: `The app does not share ${args.path}` }] }
      })
      build.onLoad({ filter: /.*/, namespace: "app" }, (args) => ({
        contents: `module.exports = ${
          FROM_APP[args.path] ??
          `window.PluginSDK.require(${JSON.stringify(args.path)})`
        }`,
      }))
    },
  }
}

/** `.a::before` -> `.a:where([data-plugin="x"], [data-plugin="x"] *)::before`. */
function scopeSelectors(name) {
  const mine = `[data-plugin="${name}"]`
  const where = `:where(${mine}, ${mine} *)`
  return selectorParser((root) => {
    root.each((selector) => {
      const text = String(selector).trim()
      // Variables for the whole plugin, written as for a whole page.
      if (text === ":root" || text === ":host") {
        selector.replaceWith(selectorParser.string({ value: mine }))
        return
      }
      // On the part the rule styles: after its last space or `>`, before `::before`.
      const parts = selector.nodes
      let start = parts.length
      while (start > 0 && parts[start - 1].type !== "combinator") start--
      const pseudo = parts
        .slice(start)
        .find((part) => part.type === "pseudo" && part.value.startsWith("::"))
      const scope = selectorParser.string({ value: where })
      if (pseudo) {
        // A space here would move the pseudo-element to the descendants.
        if (parts.indexOf(pseudo) === start) {
          scope.spaces.before = pseudo.spaces.before
          pseudo.spaces.before = ""
        }
        selector.insertBefore(pseudo, scope)
      }
      else selector.append(scope)
    })
  })
}

export function scope(name) {
  const selectors = scopeSelectors(name)
  return {
    postcssPlugin: "scope-to-plugin",
    OnceExit(css) {
      css.walkRules((rule) => {
        for (let up = rule.parent; up; up = up.parent) {
          // Nested rules follow their parent; keyframe steps are not selectors.
          if (up.type === "rule") return
          if (up.type === "atrule" && up.name.endsWith("keyframes")) return
        }
        rule.selector = selectors.processSync(rule.selector)
      })
    },
  }
}

async function styles(folder, name) {
  const own = path.join(folder, "web/src/styles.css")
  const url = (file) => JSON.stringify(file.split(path.sep).join("/"))
  const input = [
    // The app's tokens to build with, none of its CSS: it is already on the page.
    '@import "tailwindcss/theme.css" theme(reference);',
    '@import "tailwindcss/utilities.css" layer(utilities) source(none);',
    '@reference "tw-animate-css";',
    '@reference "shadcn/tailwind.css";',
    '@reference "./theme.css";',
    `@source ${url(path.join(folder, "web/src"))};`,
    fs.existsSync(own) ? `@import ${url(own)};` : "",
  ].join("\n")
  const result = await postcss([
    tailwind({ optimize: false }),
    scope(name),
  ]).process(input, { from: path.join(UI, "src/styles/plugin.css") })
  return result.css
}

export async function buildPlugin(folder) {
  folder = path.resolve(folder)
  const manifest = path.join(folder, "plugin.json")
  const { name, web } = JSON.parse(fs.readFileSync(manifest, "utf8"))
  if (!/^[a-z0-9][a-z0-9-]{0,63}$/.test(name ?? ""))
    throw new Error(`${manifest} needs a name`)
  const entry = ["tsx", "ts", "jsx", "js"]
    .map((ext) => path.join(folder, `web/src/index.${ext}`))
    .find((file) => fs.existsSync(file))
  if (!entry) throw new Error(`There is no web/src/index.tsx in ${folder}`)
  await esbuild.build({
    entryPoints: [entry],
    outfile: path.join(folder, "web/dist/index.js"),
    bundle: true,
    format: "iife",
    jsx: "automatic",
    minify: true,
    define: { "process.env.NODE_ENV": '"production"' },
    // For the icons, when the plugin has not installed its own.
    nodePaths: [path.join(UI, "node_modules")],
    plugins: [fromApp(web?.shared ?? [])],
    logLevel: "silent",
  })
  fs.writeFileSync(path.join(folder, "web/dist/index.css"), await styles(folder, name))
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  // `pnpm build-plugin` runs here: a folder is meant from where it was typed.
  const [folder] = process.argv.slice(2)
  if (!folder) {
    console.error("Usage: pnpm build-plugin <plugin folder>")
    process.exit(1)
  }
  await buildPlugin(path.resolve(process.env.INIT_CWD ?? "", folder))
  console.log("Built web/dist/index.js and web/dist/index.css")
}
