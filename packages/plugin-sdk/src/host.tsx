"use client"

/** Where the app shows what plugins registered. */
import * as React from "react"
import { useTranslation } from "react-i18next"

import { Spinner } from "@workspace/ui/components/spinner"

import { refreshPlugins } from "@workspace/plugin-sdk/loader"
import { PluginName } from "@workspace/plugin-sdk/name"
import {
  EMPTY,
  getState,
  subscribe,
  type PluginMenuDef,
  type SlotName,
} from "@workspace/plugin-sdk/registry"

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

/** A plugin's component, so that one that throws takes only itself down. */
function Contained({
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

/** Loads the plugins. Put it once inside the signed-in app. */
export function PluginLoader() {
  React.useEffect(() => {
    void refreshPlugins()
  }, [])
  return null
}

export function PluginSlot({ name }: { name: SlotName }) {
  const { registered } = usePlugins()
  return [...registered].flatMap(([plugin, { slots }]) =>
    slots
      .filter((s) => s.slot === name)
      .map(({ component: Component }, i) => (
        <Contained key={`${plugin}/${i}`} plugin={plugin}>
          <Component />
        </Contained>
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
  const key = path.endsWith("/") ? path : `${path}/`
  // Until the server has said, showing the built-in page could make it flash.
  if (!listed) return <Spinner className="mx-auto" />
  const plugin = listed.find((p) => p.replaces.includes(key))?.name
  if (!plugin) return children
  const Component = registered.get(plugin)?.replaced.get(key)
  if (Component)
    return (
      <Contained plugin={plugin}>
        <Component />
      </Contained>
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
      <Contained key={`${plugin}/${page}`} plugin={plugin}>
        <found.component />
      </Contained>
    )
  const waiting =
    !listed || (listed.some((p) => p.name === plugin) && !settled.has(plugin))
  if (waiting) return <Spinner className="mx-auto" />
  return <p className="text-muted-foreground">{t("plugins.noPage")}</p>
}

export const pluginPageUrl = (plugin: string, page: string) =>
  `/p/?${new URLSearchParams({ plugin, page })}`

/** The menu entries of the plugins that are loaded. */
export function usePluginMenu(): (PluginMenuDef & {
  plugin: string
  url: string
})[] {
  const { registered } = usePlugins()
  return [...registered].flatMap(([plugin, { menu }]) =>
    menu.map((entry) => ({
      ...entry,
      plugin,
      url: pluginPageUrl(plugin, entry.page),
    }))
  )
}

export function usePluginPageTitle(plugin: string, page: string) {
  return usePlugins().registered.get(plugin)?.pages.get(page)?.title
}
