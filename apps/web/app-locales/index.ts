import type { LanguageCode } from "@workspace/i18n"

import editorEn from "@workspace/flow-editor/locales/en.json"
import studioEn from "@workspace/studio-web/locales/en.json"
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
export const appEnglish = { ...en, flowEditor: editorEn, studioWeb: studioEn }

type Strings = Promise<{ default: Record<string, object> }>

/** This app's strings in one language, with those of its packages. */
const withPackages =
  (
    app: () => Strings,
    editor: () => Promise<{ default: object }>,
    studio: () => Promise<{ default: object }>
  ) =>
  async () => ({
    default: {
      ...(await app()).default,
      flowEditor: (await editor()).default,
      studioWeb: (await studio()).default,
    },
  })

/** The other languages this app has strings for, e.g. `de: () => import("./de.json")`. */
export const appLoaders: Partial<
  Record<LanguageCode, () => Promise<{ default: Record<string, object> }>>
> = {
  fr: withPackages(
    () => import("./fr.json"),
    () => import("@workspace/flow-editor/locales/fr.json"),
    () => import("@workspace/studio-web/locales/fr.json")
  ),
  de: withPackages(
    () => import("./de.json"),
    () => import("@workspace/flow-editor/locales/de.json"),
    () => import("@workspace/studio-web/locales/de.json")
  ),
  es: withPackages(
    () => import("./es.json"),
    () => import("@workspace/flow-editor/locales/es.json"),
    () => import("@workspace/studio-web/locales/es.json")
  ),
  "pt-PT": withPackages(
    () => import("./pt-PT.json"),
    () => import("@workspace/flow-editor/locales/pt-PT.json"),
    () => import("@workspace/studio-web/locales/pt-PT.json")
  ),
  "pt-BR": withPackages(
    () => import("./pt-BR.json"),
    () => import("@workspace/flow-editor/locales/pt-BR.json"),
    () => import("@workspace/studio-web/locales/pt-BR.json")
  ),
  ko: withPackages(
    () => import("./ko.json"),
    () => import("@workspace/flow-editor/locales/ko.json"),
    () => import("@workspace/studio-web/locales/ko.json")
  ),
  it: withPackages(
    () => import("./it.json"),
    () => import("@workspace/flow-editor/locales/it.json"),
    () => import("@workspace/studio-web/locales/it.json")
  ),
  nl: withPackages(
    () => import("./nl.json"),
    () => import("@workspace/flow-editor/locales/nl.json"),
    () => import("@workspace/studio-web/locales/nl.json")
  ),
  pl: withPackages(
    () => import("./pl.json"),
    () => import("@workspace/flow-editor/locales/pl.json"),
    () => import("@workspace/studio-web/locales/pl.json")
  ),
  ru: withPackages(
    () => import("./ru.json"),
    () => import("@workspace/flow-editor/locales/ru.json"),
    () => import("@workspace/studio-web/locales/ru.json")
  ),
  uk: withPackages(
    () => import("./uk.json"),
    () => import("@workspace/flow-editor/locales/uk.json"),
    () => import("@workspace/studio-web/locales/uk.json")
  ),
  tr: withPackages(
    () => import("./tr.json"),
    () => import("@workspace/flow-editor/locales/tr.json"),
    () => import("@workspace/studio-web/locales/tr.json")
  ),
  ja: withPackages(
    () => import("./ja.json"),
    () => import("@workspace/flow-editor/locales/ja.json"),
    () => import("@workspace/studio-web/locales/ja.json")
  ),
  "zh-CN": withPackages(
    () => import("./zh-CN.json"),
    () => import("@workspace/flow-editor/locales/zh-CN.json"),
    () => import("@workspace/studio-web/locales/zh-CN.json")
  ),
  "zh-TW": withPackages(
    () => import("./zh-TW.json"),
    () => import("@workspace/flow-editor/locales/zh-TW.json"),
    () => import("@workspace/studio-web/locales/zh-TW.json")
  ),
  hi: withPackages(
    () => import("./hi.json"),
    () => import("@workspace/flow-editor/locales/hi.json"),
    () => import("@workspace/studio-web/locales/hi.json")
  ),
  id: withPackages(
    () => import("./id.json"),
    () => import("@workspace/flow-editor/locales/id.json"),
    () => import("@workspace/studio-web/locales/id.json")
  ),
  vi: withPackages(
    () => import("./vi.json"),
    () => import("@workspace/flow-editor/locales/vi.json"),
    () => import("@workspace/studio-web/locales/vi.json")
  ),
  sv: withPackages(
    () => import("./sv.json"),
    () => import("@workspace/flow-editor/locales/sv.json"),
    () => import("@workspace/studio-web/locales/sv.json")
  ),
  cs: withPackages(
    () => import("./cs.json"),
    () => import("@workspace/flow-editor/locales/cs.json"),
    () => import("@workspace/studio-web/locales/cs.json")
  ),
  ro: withPackages(
    () => import("./ro.json"),
    () => import("@workspace/flow-editor/locales/ro.json"),
    () => import("@workspace/studio-web/locales/ro.json")
  ),
}
