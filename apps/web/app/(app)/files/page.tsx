"use client"

import { useTranslation } from "react-i18next"

import { FilesPage } from "@workspace/studio-web/files/files-page"

const ROOTS = [
  "source-assets",
  "docs",
  "tools/manifests",
  "unreal/game/Saved/Screenshots",
]

export default function Files() {
  const { t } = useTranslation("studio")
  return <FilesPage roots={ROOTS} description={t("filesPage.description")} />
}
