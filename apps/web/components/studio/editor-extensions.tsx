/**
 * What installed plugins add to the workflow editor. A plugin's script registers with
 * `plugin.extend(point, item)` (docs/PLUGIN_SDK.md); what it gives is checked here, and what
 * it throws stays here.
 */
import * as React from "react"

import type { EditorExtensions } from "@workspace/flow-editor/extensions"
import {
  PluginContained,
  usePluginExtensions,
  usePluginTitles,
} from "@workspace/plugin-sdk/host"
import { failed } from "@workspace/studio-web/ui"

type Item = Record<string, unknown>
type Icon = React.ComponentType<{ className?: string }>

/** The items of a point that have what they need, with a key each. */
function usePoint(point: string, needs: Record<string, "string" | "function">) {
  const found = usePluginExtensions<Item>(point)
  return React.useMemo(
    () =>
      found.flatMap(({ plugin, item }, index) => {
        const whole = Object.entries(needs).every(
          ([name, kind]) => typeof item?.[name] === kind
        )
        if (!whole) console.error(`Plugin ${plugin}: not an item of ${point}`)
        return whole ? [{ plugin, item, key: `${plugin}/${index}` }] : []
      }),
    [found, needs, point]
  )
}

/** Runs a plugin's function, and says when it fails rather than letting it take the editor. */
function guarded(plugin: string, run: () => unknown) {
  const said = (error: unknown) => {
    console.error(`Plugin ${plugin}:`, error)
    failed(error)
  }
  try {
    void Promise.resolve(run()).catch(said)
  } catch (error) {
    said(error)
  }
}

const MENU = { title: "string", run: "function" } as const
const TOOL = { title: "string", run: "function" } as const
const BODY = { type: "string", component: "function" } as const
const WIDGET = {
  type: "string",
  param: "string",
  component: "function",
} as const
const LISTENER = { on: "function" } as const

const drawn = (plugin: string, item: Item, props: object) => (
  <PluginContained plugin={plugin}>
    {React.createElement(item.component as React.ComponentType<object>, props)}
  </PluginContained>
)

export function useEditorExtensions(): EditorExtensions {
  const menu = usePoint("editor.node.menu", MENU)
  const toolbar = usePoint("editor.toolbar", TOOL)
  const bodies = usePoint("editor.node.body", BODY)
  const widgets = usePoint("editor.node.widget", WIDGET)
  const listeners = usePoint("editor.events", LISTENER)
  const translated = usePluginTitles()
  return React.useMemo(
    () => ({
      nodeMenu: menu.map(({ plugin, item, key }) => ({
        key,
        title: translated(plugin, item.title as string),
        icon: item.icon as Icon | undefined,
        types: Array.isArray(item.types) ? (item.types as string[]) : undefined,
        run: (node) =>
          guarded(plugin, () => (item.run as (n: unknown) => unknown)(node)),
      })),
      toolbar: toolbar.map(({ plugin, item, key }) => ({
        key,
        title: translated(plugin, item.title as string),
        icon: item.icon as Icon | undefined,
        run: (graph) =>
          guarded(plugin, () =>
            (item.run as (g: unknown) => unknown)(structuredClone(graph))
          ),
      })),
      bodies: bodies.map(({ plugin, item, key }) => ({
        key,
        type: item.type as string,
        render: (node) => drawn(plugin, item, { node }),
      })),
      widgets: widgets.map(({ plugin, item }) => ({
        type: item.type as string,
        param: item.param as string,
        render: (field) => drawn(plugin, item, field),
      })),
      events: listeners.length
        ? (event) =>
            listeners.forEach(({ plugin, item }) =>
              guarded(plugin, () => (item.on as (e: unknown) => unknown)(event))
            )
        : undefined,
    }),
    [menu, toolbar, bodies, widgets, listeners, translated]
  )
}
