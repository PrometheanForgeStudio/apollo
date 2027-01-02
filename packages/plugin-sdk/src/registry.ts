/** What the installed plugins have registered, and what is still loading. */
import type { ComponentType } from "react"

/** The places in the app's own pages a plugin can put a component. */
export const SLOTS = ["page.top", "page.bottom", "header", "dashboard"] as const
export type SlotName = (typeof SLOTS)[number]

export type PluginPageDef = {
  title: string
  component: ComponentType
  adminOnly?: boolean
}

export type PluginMenuDef = {
  /** The id of one of the plugin's pages, or `path`. */
  page?: string
  /** An address the plugin draws, from its manifest's `web.replaces`. */
  path?: string
  title: string
  icon?: ComponentType<{ className?: string }>
  adminOnly?: boolean
  /** With `path`: the sidebar group it joins, after the app's own entries there. One of the
   * app's areas (`@workspace/app-shell/features`); otherwise it is listed under Plugins. */
  area?: string
}

/** What a plugin is handed to register with. */
export type PluginRegistrar = {
  name: string
  page: (id: string, page: PluginPageDef) => void
  menu: (entry: PluginMenuDef) => void
  slot: (slot: SlotName, component: ComponentType) => void
  /** Takes a built-in page's place. The path must be in the manifest's `web.replaces`. */
  replace: (path: string, component: ComponentType) => void
  /**
   * Adds to a point that a part of the app names, such as an editor's menu. That part says
   * what the item is; the SDK only keeps it.
   */
  extend: (point: string, item: unknown) => void
  /** The plugin's strings by language, such as `en` or `pt-BR`. */
  translations: (byLanguage: Record<string, object>) => void
}

/** An approved plugin with web code, as the server lists it. */
export type PluginWeb = {
  name: string
  title: string
  hash: string
  script: string
  style: string | null
  replaces: string[]
}

export type Registration = {
  pages: Map<string, PluginPageDef>
  menu: PluginMenuDef[]
  slots: { slot: SlotName; component: ComponentType }[]
  replaced: Map<string, ComponentType>
  extensions: { point: string; item: unknown }[]
  translations: Record<string, object>
}

export type PluginState = {
  /** In the order to load them. Null until the server has said. */
  listed: PluginWeb[] | null
  /** Those whose script has run, failed or taken too long: nothing waits for them. */
  settled: ReadonlySet<string>
  registered: ReadonlyMap<string, Registration>
}

export const EMPTY: PluginState = {
  listed: null,
  settled: new Set(),
  registered: new Map(),
}

let state = EMPTY
const listeners = new Set<() => void>()

export const getState = () => state

export function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function change(next: Partial<PluginState>) {
  state = { ...state, ...next }
  listeners.forEach((listener) => listener())
}

export function settle(name: string) {
  if (!state.settled.has(name))
    change({ settled: new Set([...state.settled, name]) })
}

/** A new list: what is gone or changed loses what it registered. Returns what to load. */
export function list(next: PluginWeb[]): PluginWeb[] {
  const before = new Map(state.listed?.map((p) => [p.name, p.hash]))
  const kept = next.filter((p) => before.get(p.name) === p.hash)
  const names = new Set(kept.map((p) => p.name))
  change({
    listed: next,
    settled: new Set([...state.settled].filter((name) => names.has(name))),
    registered: new Map(
      [...state.registered].filter(([name]) => names.has(name))
    ),
  })
  return next.filter((p) => !names.has(p.name))
}

/** What the plugins added to a point, in the order they were loaded. */
export const extensionsAt = (
  point: string,
  registered: PluginState["registered"]
): { plugin: string; item: unknown }[] =>
  [...registered].flatMap(([plugin, { extensions }]) =>
    extensions
      .filter((e) => e.point === point)
      .map(({ item }) => ({ plugin, item }))
  )

/** `/a` -> `/a/`: the way addresses are written in a manifest. */
export const withSlash = (path: string) =>
  path.endsWith("/") ? path : `${path}/`

/** Whether a plugin draws this address. */
export const isPluginPath = (path: string) =>
  !!state.listed?.some((p) => p.replaces.includes(withSlash(path)))

export function register(
  name: string,
  setup: (plugin: PluginRegistrar) => void
) {
  const listed = state.listed?.find((p) => p.name === name)
  if (!listed) return
  const made: Registration = {
    pages: new Map(),
    menu: [],
    slots: [],
    replaced: new Map(),
    extensions: [],
    translations: {},
  }
  try {
    setup({
      name,
      page: (id, page) => made.pages.set(id, page),
      menu: (entry) => {
        if (entry.path ? !listed.replaces.includes(entry.path) : !entry.page)
          throw new Error(`${name}: a menu entry leads to a page or a replaced path`)
        made.menu.push(entry)
      },
      slot: (slot, component) => made.slots.push({ slot, component }),
      replace: (path, component) => {
        if (!listed.replaces.includes(path))
          throw new Error(`${path} is not in ${name}'s web.replaces`)
        made.replaced.set(path, component)
      },
      extend: (point, item) => made.extensions.push({ point, item }),
      translations: (byLanguage) =>
        Object.assign(made.translations, byLanguage),
    })
  } catch (error) {
    // Half a plugin is not loaded.
    console.error(`Plugin ${name}:`, error)
    return
  }
  change({ registered: new Map([...state.registered, [name, made]]) })
}
