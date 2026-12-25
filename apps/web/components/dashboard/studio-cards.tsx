"use client"

import { StatCard } from "@/components/dashboard/stat-card"
import { useStudio } from "@/lib/studio/api"
import type { AssetSummary, Gate, Run } from "@/lib/studio/types"

export function AssetsCard() {
  const { data } = useStudio<{ assets: AssetSummary[] }>("/assets")
  const exported = data?.assets.filter(
    (a) => a.latest_version?.level === "exported"
  ).length
  return (
    <StatCard title="Assets" href="/assets/" value={data?.assets.length}>
      <p className="text-xs text-muted-foreground">
        {exported === undefined ? "" : `${exported} exported`}
      </p>
    </StatCard>
  )
}

export function ReviewsCard() {
  const { data } = useStudio<{ pending: Gate[] }>("/reviews", 15000)
  return (
    <StatCard
      title="Waiting on you"
      href="/reviews/"
      value={data?.pending.length}
    >
      <p className="text-xs text-muted-foreground">approval gates</p>
    </StatCard>
  )
}

export function RunsCard() {
  const { data } = useStudio<Run[]>("/runs?limit=100", 5000)
  const queued = data?.filter((r) => r.status === "queued").length
  return (
    <StatCard
      title="Running now"
      href="/runs/"
      value={data?.filter((r) => r.status === "running").length}
    >
      <p className="text-xs text-muted-foreground">
        {queued ? `${queued} waiting` : ""}
      </p>
    </StatCard>
  )
}
