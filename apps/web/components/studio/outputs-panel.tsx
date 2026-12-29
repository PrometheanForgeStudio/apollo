"use client"

import { ChecksCard } from "@/components/studio/outputs/checks-card"
import { DownloadCard } from "@/components/studio/outputs/download-card"
import { ReferenceCard } from "@/components/studio/outputs/reference-card"
import { useOutputs } from "@/components/studio/outputs/use-outputs"

/** Checks and files made from one version. Neither changes the version. */
export function OutputsPanel({
  asset,
  version,
  onStarted,
}: {
  asset: string
  version: string
  onStarted: (run: string) => void
}) {
  const outputs = useOutputs({ asset, version, onStarted })

  return (
    <div className="grid gap-4">
      <ReferenceCard asset={asset} outputs={outputs} />
      <ChecksCard version={version} outputs={outputs} />
      <DownloadCard outputs={outputs} />
    </div>
  )
}
