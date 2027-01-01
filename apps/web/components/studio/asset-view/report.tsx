"use client"

import * as React from "react"
import { Muted } from "@workspace/studio-web/ui"
import { Findings } from "@/components/studio/findings"
import { versionUrl } from "@workspace/studio-web/api"
import type { ValidationReport, VersionRecord } from "@/lib/studio/types"

export function Report({
  asset,
  version,
  path,
  absent,
  fix,
  onNoted,
  onStarted,
}: {
  asset: string
  version: string
  path?: string
  absent: string
  fix?: VersionRecord
  onNoted: () => void
  onStarted: (run: string) => void
}) {
  const [report, setReport] = React.useState<{
    path: string
    data: ValidationReport | null
  }>()
  React.useEffect(() => {
    if (!path) return
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? (r.json() as Promise<ValidationReport>) : null))
      .catch(() => null)
      .then((data) => !cancelled && setReport({ path, data }))
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  const shown = path && report?.path === path ? report.data : null
  return shown ? (
    <Findings
      asset={asset}
      version={version}
      report={shown}
      record={fix}
      onNoted={onNoted}
      onStarted={onStarted}
    />
  ) : (
    <Muted>{absent}</Muted>
  )
}
