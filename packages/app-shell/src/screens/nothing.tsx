"use client"

import { useTranslation } from "react-i18next"

/** What an address with no page of its own shows, where no plugin draws over it. */
export function Nothing() {
  const { t } = useTranslation("settings")
  return <p className="text-muted-foreground">{t("plugins.nothing")}</p>
}
