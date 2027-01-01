"use client"

/** Where the app shows what plugins registered. */
import * as React from "react"
import { useTranslation } from "react-i18next"

import { Spinner } from "@workspace/ui/components/spinner"

import { refreshPlugins } from "@workspace/plugin-sdk/loader"
import { PluginName } from "@workspace/plugin-sdk/name"
import {
  EMPTY,
  extensionsAt,
  getState,
  isPluginPath,
  subscribe,
  type PluginMenuDef,
  type SlotName,
  withSlash,
} from "@workspace/plugin-sdk/registry"
import { usePluginTitles } from "@workspace/plugin-sdk/text"

export { usePluginTitles }

const usePlugins = () =>
  React.useSyncExternalStore(subscribe, getState, () => EMPTY)

class Boundary extends React.Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  { failed: boolean }
> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}

/**
 * A plugin's component, so that one that throws takes only itself down and its styles
 * apply. Around anything of a plugin that a part of the app draws itself.
 */
export function PluginContained({
  plugin,
  children,
}: {
  plugin: string
  children: React.ReactNode
}) {
  const { t } = useTranslation("settings")
  return (
    <Boundary
      fallback={
        <p className="text-sm text-destructive">
          {t("plugins.broken", { name: plugin })}
        </p>
      }
    >
      <PluginName value={plugin}>
        <div data-plugin={plugin} className="contents">
          {children}
        </div>
      </PluginName>
    </Boundary>
  )
}

/**
 * A link to an address a plugin draws goes there in place: the app's router knows no page for
 * it and would load the whole app again.
 */
function follow(event: MouseEvent) {
  const { defaultPrevented, button, metaKey, ctrlKey, shiftKey, altKey } = event
  if (defaultPrevented || button || metaKey || ctrlKey || shiftKey || altKey)
    return
  const link = (event.target as Element).closest?.<HTMLAnchorElement>("a[href]")
  if (!link || link.hasAttribute("download")) return
  if (link.target && link.target !== "_self") return
  if (link.origin !== location.origin || !isPluginPath(link.pathname)) return
  // Next's own link sees this and does nothing.
  event.preventDefault()
  history.pushState(null, "", link.href)
  window.scrollTo(0, 0)
}

/** Loads the plugins. Put it once inside the signed-in app. */
export function PluginLoader() {
  React.useEffect(() => {
    void refreshPlugins()
    document.addEventListener("click", follow, true)
    return () => document.removeEventListener("click", follow, true)
  }, [])
  return null
}

export function PluginSlot({ name }: { name: SlotName }) {
  const { registered } = usePlugins()
  return [...registered].flatMap(([plugin, { slots }]) =>
    slots
      .filter((s) => s.slot === name)
      .map(({ component: Component }, i) => (
        <PluginContained key={`${plugin}/${i}`} plugin={plugin}>
          <Component />
        </PluginContained>
      ))
  )
}

/** The built-in page at `path`, or the plugin's that takes its place. */
export function Replaceable({
  path,
  children,
}: {
  path: string
  children: React.ReactNode
}) {
  const { listed, settled, registered } = usePlugins()
  const key = withSlash(path)
  // Until the server has said, showing the built-in page could make it flash.
  if (!listed) return <Spinner className="mx-auto" />
  const plugin = listed.find((p) => p.replaces.includes(key))?.name
  if (!plugin) return children
  const Component = registered.get(plugin)?.replaced.get(key)
  if (Component)
    return (
      <PluginContained plugin={plugin}>
        <Component />
      </PluginContained>
    )
  return settled.has(plugin) ? children : <Spinner className="mx-auto" />
}

/** A plugin's own page, at /p/?plugin=<name>&page=<id>. */
export function PluginPage({
  plugin,
  page,
  isAdmin,
}: {
  plugin: string
  page: string
  isAdmin: boolean
}) {
  const { t } = useTranslation("settings")
  const { listed, settled, registered } = usePlugins()
  const found = registered.get(plugin)?.pages.get(page)
  if (found && (isAdmin || !found.adminOnly))
    return (
      <PluginContained key={`${plugin}/${page}`} plugin={plugin}>
        <found.component />
      </PluginContained>
    )
  const waiting =
    !listed || (listed.some((p) => p.name === plugin) && !settled.has(plugin))
  if (waiting) return <Spinner className="mx-auto" />
  return <p className="text-muted-foreground">{t("plugins.noPage")}</p>
}

/** What plugins added to `point` with `extend`. `T` is what that point takes: check it. */
export function usePluginExtensions<T>(
  point: string
): { plugin: string; item: T }[] {
  const { registered } = usePlugins()
  return React.useMemo(
    () => extensionsAt(point, registered) as { plugin: string; item: T }[],
    [point, registered]
  )
}

export const pluginPageUrl = (plugin: string, page: string) =>
  `/p/?${new URLSearchParams({ plugin, page })}`

/** The menu entries of the plugins that are loaded. */
export function usePluginMenu(): (PluginMenuDef & {
  plugin: string
  url: string
})[] {
  const { registered } = usePlugins()
  const title = usePluginTitles()
  return [...registered].flatMap(([plugin, { menu }]) =>
    menu.map((entry) => ({
      ...entry,
      title: title(plugin, entry.title),
      plugin,
      url: entry.path ?? pluginPageUrl(plugin, entry.page!),
    }))
  )
}

export function usePluginPageTitle(plugin: string, page: string) {
  const title = usePluginTitles()
  const found = usePlugins().registered.get(plugin)?.pages.get(page)?.title
  return found === undefined ? undefined : title(plugin, found)
}
