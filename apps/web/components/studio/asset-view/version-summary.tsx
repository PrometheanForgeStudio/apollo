"use client"

import { useTranslation } from "react-i18next"
import {
  LevelBadge,
  LicenceBadge,
  StatusBadge,
} from "@/components/studio/badges"
import { Problem } from "@/components/studio/common"
import type { VersionRecord } from "@/lib/studio/types"
import { when } from "./utils"

export function VersionSummary({
  rec,
  status,
}: {
  rec: VersionRecord
  status: string
}) {
  const { t } = useTranslation("studio")
  return (
    <>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <LevelBadge level={rec.level} />
        <LicenceBadge classification={rec.licence?.classification} />
        <StatusBadge status={status} />
        {rec.exported && rec.level !== "exported" ? (
          <span className="text-xs text-amber-600 dark:text-amber-300">
            {t("assetViewPage.notVerified")}
          </span>
        ) : null}
        <span className="text-xs text-muted-foreground">
          {rec.pipeline} ·{" "}
          {t("assetViewPage.started", {
            time: rec.started_at ? when(rec.started_at) : "—",
          })}
          {rec.ended_at
            ? ` · ${t("assetViewPage.ended", { time: when(rec.ended_at) })}`
            : ""}
        </span>
      </div>
      <Problem error={rec.error ?? undefined} />
    </>
  )
}
