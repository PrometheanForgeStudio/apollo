import type { LanguageCode } from "@workspace/i18n"

import en from "./en.json"

/**
 * This app's own strings; the template leaves them empty, so taking a template update never
 * conflicts here. See README.md in this folder.
 */
export const appEnglish = en

/** The other languages this app has strings for, e.g. `de: () => import("./de.json")`. */
export const appLoaders: Partial<
  Record<LanguageCode, () => Promise<{ default: Record<string, object> }>>
> = {}
