import type { LanguageCode } from "@workspace/i18n"

import editorEn from "@workspace/flow-editor/locales/en.json"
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
export const appEnglish = { ...en, flowEditor: editorEn }

type Strings = Promise<{ default: Record<string, object> }>

/** This app's strings in one language, with those of the editor package. */
const withEditor =
  (app: () => Strings, editor: () => Promise<{ default: object }>) =>
  async () => ({
    default: {
      ...(await app()).default,
      flowEditor: (await editor()).default,
    },
  })

/** The other languages this app has strings for, e.g. `de: () => import("./de.json")`. */
export const appLoaders: Partial<
  Record<LanguageCode, () => Promise<{ default: Record<string, object> }>>
> = {
  fr: withEditor(
    () => import("./fr.json"),
    () => import("@workspace/flow-editor/locales/fr.json")
  ),
  de: withEditor(
    () => import("./de.json"),
    () => import("@workspace/flow-editor/locales/de.json")
  ),
  es: withEditor(
    () => import("./es.json"),
    () => import("@workspace/flow-editor/locales/es.json")
  ),
  "pt-PT": withEditor(
    () => import("./pt-PT.json"),
    () => import("@workspace/flow-editor/locales/pt-PT.json")
  ),
  "pt-BR": withEditor(
    () => import("./pt-BR.json"),
    () => import("@workspace/flow-editor/locales/pt-BR.json")
  ),
  ko: withEditor(
    () => import("./ko.json"),
    () => import("@workspace/flow-editor/locales/ko.json")
  ),
  it: withEditor(
    () => import("./it.json"),
    () => import("@workspace/flow-editor/locales/it.json")
  ),
  nl: withEditor(
    () => import("./nl.json"),
    () => import("@workspace/flow-editor/locales/nl.json")
  ),
  pl: withEditor(
    () => import("./pl.json"),
    () => import("@workspace/flow-editor/locales/pl.json")
  ),
  ru: withEditor(
    () => import("./ru.json"),
    () => import("@workspace/flow-editor/locales/ru.json")
  ),
  uk: withEditor(
    () => import("./uk.json"),
    () => import("@workspace/flow-editor/locales/uk.json")
  ),
  tr: withEditor(
    () => import("./tr.json"),
    () => import("@workspace/flow-editor/locales/tr.json")
  ),
  ja: withEditor(
    () => import("./ja.json"),
    () => import("@workspace/flow-editor/locales/ja.json")
  ),
  "zh-CN": withEditor(
    () => import("./zh-CN.json"),
    () => import("@workspace/flow-editor/locales/zh-CN.json")
  ),
  "zh-TW": withEditor(
    () => import("./zh-TW.json"),
    () => import("@workspace/flow-editor/locales/zh-TW.json")
  ),
  hi: withEditor(
    () => import("./hi.json"),
    () => import("@workspace/flow-editor/locales/hi.json")
  ),
  id: withEditor(
    () => import("./id.json"),
    () => import("@workspace/flow-editor/locales/id.json")
  ),
  vi: withEditor(
    () => import("./vi.json"),
    () => import("@workspace/flow-editor/locales/vi.json")
  ),
  sv: withEditor(
    () => import("./sv.json"),
    () => import("@workspace/flow-editor/locales/sv.json")
  ),
  cs: withEditor(
    () => import("./cs.json"),
    () => import("@workspace/flow-editor/locales/cs.json")
  ),
  ro: withEditor(
    () => import("./ro.json"),
    () => import("@workspace/flow-editor/locales/ro.json")
  ),
}
