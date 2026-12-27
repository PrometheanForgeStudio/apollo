import "i18next"

import type { appEnglish } from "@/app-locales"
import type en from "@workspace/i18n/locales/en"

type Template = typeof en
type App = typeof appEnglish
type Merged = {
  [N in keyof Template | keyof App]: (N extends keyof Template
    ? Template[N]
    : unknown) &
    (N extends keyof App ? App[N] : unknown)
}

// Makes t("namespace:key") check against the English files: a typo fails typecheck.
declare module "i18next" {
  interface CustomTypeOptions {
    defaultNS: "common"
    resources: Merged
  }
}
