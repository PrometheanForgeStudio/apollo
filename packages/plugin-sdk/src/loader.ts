/** Asks the server which plugins have web code, and runs their scripts. */
import {
  getState,
  list,
  settle,
  subscribe,
  type PluginWeb,
} from "@workspace/plugin-sdk/registry"
import { SDK } from "@workspace/plugin-sdk/sdk"
import { syncText } from "@workspace/plugin-sdk/text"

// Subscribed before any component, so a plugin's strings are there when it is drawn.
subscribe(() => syncText(getState().registered))

/** How long a page that a plugin replaces waits for it. */
const PATIENCE_MS = 10_000

const fileUrl = (plugin: PluginWeb, path: string) =>
  `/api/plugins/${plugin.name}/files/${path}?v=${plugin.hash}`

/** One stylesheet for each plugin that has one, and none for those that are gone. */
function styles(plugins: PluginWeb[]) {
  const wanted = new Map(
    plugins.flatMap((p) => (p.style ? [[fileUrl(p, p.style), p.name]] : []))
  )
  for (const link of document.querySelectorAll("link[data-plugin-style]"))
    if (!wanted.delete(link.getAttribute("href") ?? "")) link.remove()
  for (const [href, name] of wanted) {
    const link = document.createElement("link")
    link.rel = "stylesheet"
    link.href = href
    link.dataset.pluginStyle = name
    document.head.append(link)
  }
}

function load(plugin: PluginWeb) {
  const script = document.createElement("script")
  script.src = fileUrl(plugin, plugin.script)
  // In the order listed, so a plugin runs after those it needs.
  script.async = false
  script.dataset.plugin = plugin.name
  script.onload = () => settle(plugin.name)
  script.onerror = () => settle(plugin.name)
  setTimeout(() => settle(plugin.name), PATIENCE_MS)
  document
    .querySelector(`script[data-plugin="${plugin.name}"]`)
    ?.remove()
  document.head.append(script)
}

/** Call once signed in, and again after plugins were installed, approved or removed. */
export async function refreshPlugins(): Promise<void> {
  window.PluginSDK = SDK
  let found: PluginWeb[] = []
  try {
    const response = await fetch("/api/plugins/web")
    if (response.ok) found = await response.json()
  } catch {
    // The app starts without plugins rather than not at all.
  }
  styles(found)
  list(found).forEach(load)
}
