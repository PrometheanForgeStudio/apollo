import type { TFunction } from "i18next"

import { formatBytes } from "@workspace/app-shell/lib/format"

export type Listing = {
  source: string
  id: string
  name: string
  author: string
  url: string
  licence: string
  faces?: number | null
  size?: number | null
}

export const facts = (m: Listing, t: TFunction<"studio">) =>
  [
    m.author,
    m.licence || t("market.noLicence"),
    m.faces ? t("market.faces", { count: m.faces }) : "",
    m.size ? formatBytes(m.size) : "",
  ]
    .filter(Boolean)
    .join(" · ")
