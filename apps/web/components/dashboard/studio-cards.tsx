"use client"

import { useTranslation } from "react-i18next"

import { StatCard } from "@workspace/app-shell/dashboard/stat-card"
import { useStudio } from "@workspace/studio-web/api"
import type { AssetSummary, Gate, Run } from "@/lib/studio/types"

export function AssetsCard() {
  const { t } = useTranslation("studio")
  const { data } = useStudio<{ assets: AssetSummary[] }>("/assets")
  const exported = data?.assets.filter(
    (a) => a.latest_version?.level === "exported"
  ).length
  return (
    <StatCard
      title={t("studioCards.assets")}
      href="/assets/"
      value={data?.assets.length}
    >
      <p className="text-xs text-muted-foreground">
        {exported === undefined
          ? ""
          : t("studioCards.exported", { count: exported })}
      </p>
    </StatCard>
  )
}

export function ReviewsCard() {
  const { t } = useTranslation("studio")
  const { data } = useStudio<{ pending: Gate[] }>("/reviews", 15000)
  return (
    <StatCard
      title={t("studioCards.waiting")}
      href="/reviews/"
      value={data?.pending.length}
    >
      <p className="text-xs text-muted-foreground">{t("studioCards.gates")}</p>
    </StatCard>
  )
}

export function RunsCard() {
  const { t } = useTranslation("studio")
  const { data } = useStudio<Run[]>("/runs?limit=100", 5000)
  const queued = data?.filter((r) => r.status === "queued").length
  return (
    <StatCard
      title={t("studioCards.running")}
      href="/runs/"
      value={data?.filter((r) => r.status === "running").length}
    >
      <p className="text-xs text-muted-foreground">
        {queued ? t("studioCards.queued", { count: queued }) : ""}
      </p>
    </StatCard>
  )
}
