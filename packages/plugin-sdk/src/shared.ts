/** The modules the app and its plugins hand one another, by the name they are imported by. */
import * as React from "react"

import { usePluginName } from "@workspace/plugin-sdk/name"

const modules = new Map<string, object>()

/** Drawn at the end of the page: these take the plugin's name along, for its styles. */
const POPUPS =
  /^(AlertDialog|Combobox|Dialog|DropdownMenu|DropdownMenuSub|HoverCard|Popover|Select|Sheet|Tooltip)Content$/

function named(Component: React.ComponentType<object>) {
  return function Named(props: object) {
    const plugin = usePluginName()
    return React.createElement(Component, {
      ...(plugin ? { "data-plugin": plugin } : {}),
      ...props,
    })
  }
}

/** Gives a module to the plugins that load after. A plugin may share its own, too. */
export function share(name: string, module: object) {
  const entries = Object.entries(module).map(([key, value]) => [
    key,
    POPUPS.test(key) ? named(value as React.ComponentType<object>) : value,
  ])
  modules.set(name, Object.fromEntries(entries))
}

/** What a built plugin's `import` of a shared module comes to. */
export function requireShared(name: string): object {
  const module = modules.get(name)
  if (!module) throw new Error(`The app does not share ${name}`)
  // Marked, so that a default import is the module's default and not the whole of it.
  return { ...module, __esModule: true }
}
