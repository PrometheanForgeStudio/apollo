"use client"

import * as React from "react"
import { RunRequest } from "@/components/studio/meant"
import { ChangeScript } from "@/components/studio/notes/change-script"
import { MarketListing } from "@/components/studio/market/listing"
import type { VersionRecord } from "@/lib/studio/types"

type Evidence = (props: {
  id: string
  version: string
  rec: VersionRecord
  stage: string
}) => React.ReactNode

/** What a person reads before deciding, by the kind of the gated stage. */
const EVIDENCE: Record<string, Evidence> = {
  request: ({ rec }) => <RunRequest record={rec} />,
  change: ({ id, version, rec }) =>
    rec.artifacts["script:script"] ? (
      <ChangeScript
        asset={id}
        version={version}
        path={rec.artifacts["script:script"].path}
        textures={String(rec.params.textures ?? "")}
      />
    ) : null,
  build: ({ rec, stage }) => (
    // The script as it will run: read it before deciding.
    <pre
      tabIndex={0}
      aria-label={stage}
      className="max-h-96 overflow-auto rounded-md border bg-muted p-2 font-mono text-xs"
    >
      {String(rec.plan.find((r) => r.id === stage)?.params?.script ?? "")}
    </pre>
  ),
  download: ({ id, version, rec }) =>
    rec.artifacts["listing:listing"] ? (
      <MarketListing
        asset={id}
        version={version}
        path={rec.artifacts["listing:listing"].path}
      />
    ) : null,
}

export function ApprovalEvidence({
  id,
  version,
  rec,
  stage,
}: {
  id: string
  version: string
  rec: VersionRecord
  stage: string
}) {
  // Every script gate is `build`, `build-2` and so on.
  const kind = /^build(-\d+)?$/.test(stage) ? "build" : stage
  const Read = Object.hasOwn(EVIDENCE, kind) ? EVIDENCE[kind] : undefined
  return Read ? (
    <Read id={id} version={version} rec={rec} stage={stage} />
  ) : null
}
