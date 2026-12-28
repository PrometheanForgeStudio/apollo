import type { LanguageCode } from "@workspace/i18n"

import en from "./en.json"
import fr from "./fr.json"
import de from "./de.json"
import es from "./es.json"
import ptPT from "./pt-PT.json"
import ptBR from "./pt-BR.json"
import ko from "./ko.json"
import it from "./it.json"
import nl from "./nl.json"
import pl from "./pl.json"
import ru from "./ru.json"
import uk from "./uk.json"
import tr from "./tr.json"
import ja from "./ja.json"
import zhCN from "./zh-CN.json"
import zhTW from "./zh-TW.json"
import hi from "./hi.json"
import id from "./id.json"
import vi from "./vi.json"
import sv from "./sv.json"
import cs from "./cs.json"
import ro from "./ro.json"

/**
 * This app's own strings; the template leaves them empty, so taking a template update never
 * conflicts here. See README.md in this folder.
 */
export const appEnglish = en

/** The other languages this app has strings for, e.g. `de: () => import("./de.json")`. */
export const appLoaders: Partial<
  Record<LanguageCode, () => Promise<{ default: Record<string, object> }>>
> = {
  fr: () => import("./fr.json"),
  de: () => import("./de.json"),
  es: () => import("./es.json"),
  "pt-PT": () => import("./pt-PT.json"),
  "pt-BR": () => import("./pt-BR.json"),
  ko: () => import("./ko.json"),
  it: () => import("./it.json"),
  nl: () => import("./nl.json"),
  pl: () => import("./pl.json"),
  ru: () => import("./ru.json"),
  uk: () => import("./uk.json"),
  tr: () => import("./tr.json"),
  ja: () => import("./ja.json"),
  "zh-CN": () => import("./zh-CN.json"),
  "zh-TW": () => import("./zh-TW.json"),
  hi: () => import("./hi.json"),
  id: () => import("./id.json"),
  vi: () => import("./vi.json"),
  sv: () => import("./sv.json"),
  cs: () => import("./cs.json"),
  ro: () => import("./ro.json"),
}
