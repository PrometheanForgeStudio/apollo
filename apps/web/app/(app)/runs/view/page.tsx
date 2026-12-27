"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"

import { Muted, PageTitle } from "@/components/studio/common"
import { RunView } from "@/components/studio/run-view"

function FromQuery() {
  const { t } = useTranslation("studio")
  const id = useSearchParams().get("id")
  return id && /^[0-9a-f]{32}$/.test(id) ? (
    <RunView key={id} id={id} />
  ) : (
    <Muted>{t("runPage.missing")}</Muted>
  )
}

export default function RunPage() {
  const { t } = useTranslation("studio")
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title={t("runPage.title")} />
      <React.Suspense>
        <FromQuery />
      </React.Suspense>
    </div>
  )
}
