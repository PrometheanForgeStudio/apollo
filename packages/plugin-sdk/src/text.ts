/** Plugins' strings, in the app's i18n: a namespace for each, falling back to English. */
import * as React from "react"
import { getI18n, useTranslation } from "react-i18next"

import { usePluginName } from "@workspace/plugin-sdk/name"
import type { Registration } from "@workspace/plugin-sdk/registry"

const space = (plugin: string) => `plugin-${plugin}`

let known: ReadonlyMap<string, Registration> = new Map()

/** Call whenever what is registered changes: the i18n follows. */
export function syncText(registered: ReadonlyMap<string, Registration>) {
  const i18n = getI18n()
  for (const [plugin, { translations }] of known)
    if (registered.get(plugin)?.translations !== translations)
      for (const language of Object.keys(translations))
        i18n.removeResourceBundle(language, space(plugin))
  for (const [plugin, { translations }] of registered)
    if (known.get(plugin)?.translations !== translations)
      for (const [language, strings] of Object.entries(translations))
        // Copied: i18next writes into what it is given.
        i18n.addResourceBundle(
          language,
          space(plugin),
          structuredClone(strings),
          true,
          true
        )
  known = registered
}

/** For a plugin's components: its own strings, in the app's language. */
export function useText() {
  const { t } = useTranslation(space(usePluginName()) as never)
  return t as unknown as (
    key: string,
    values?: Record<string, unknown>
  ) => string
}

/**
 * A title a plugin registered, translated if its strings have that very text as a key, and
 * as written if not.
 */
export function usePluginTitles() {
  const { t } = useTranslation()
  return React.useCallback(
    (plugin: string, title: string) =>
      (t as unknown as (key: string, options: object) => string)(title, {
        ns: space(plugin),
        defaultValue: title,
        // A title may well have a full stop or a colon in it.
        keySeparator: false,
        nsSeparator: false,
      }),
    [t]
  )
}
