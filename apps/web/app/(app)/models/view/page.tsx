"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"

import { StatusBadge } from "@/components/studio/badges"
import { Muted, PageTitle, Problem } from "@/components/studio/common"
import { FileGrid, repoFile } from "@/components/studio/file-preview"
import { useStudio } from "@/lib/studio/api"
import type { ModelDetail } from "@/lib/studio/types"

function Model() {
  const name = useSearchParams().get("name") ?? ""
  const { data, error } = useStudio<ModelDetail>(name ? `/models/${encodeURIComponent(name)}` : null, 10000)
  if (!data) return error ? <Problem error={error} /> : <Muted>Loading…</Muted>
  const { model, kiln } = data
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title={model.name} description={model.brief}>
        <StatusBadge status={model.approved ? "approved" : "draft"} />
        {kiln ? <a href={kiln.url} target="_blank" rel="noreferrer" className="text-sm underline underline-offset-4">Open in Kiln Studio</a> : null}
      </PageTitle>
      {model.approved?.evidence ? <Muted>Approved {model.approved.date} ({model.approved.round}): {model.approved.evidence}</Muted> : null}
      <FileGrid files={model.refs.map((r) => repoFile(r))} empty="No reference pictures." />
      {model.finals.length ? (
        <Card>
          <CardHeader><CardTitle>Finished model</CardTitle></CardHeader>
          <CardContent><FileGrid files={model.finals.map((f) => repoFile(f))} /></CardContent>
        </Card>
      ) : null}
      {model.rounds_detail.map((round) => (
        <Card key={round.name}>
          <CardHeader><CardTitle>Build {round.name}</CardTitle><CardDescription>Review sheets, models and logs.</CardDescription></CardHeader>
          <CardContent><FileGrid files={[...round.sheets, ...round.models, ...round.logs].map((f) => repoFile(f))} empty="Nothing in this build." /></CardContent>
        </Card>
      ))}
      {kiln?.notes.length ? (
        <Card>
          <CardHeader><CardTitle>Notes from Kiln Studio</CardTitle></CardHeader>
          <CardContent className="grid gap-2 text-sm">
            {kiln.notes.map((n) => <p key={`${n.on}-${n.id}`}><span className="text-muted-foreground">{n.on} · {n.status}</span> {n.text}</p>)}
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}

export default function ModelPage() {
  return (
    <React.Suspense>
      <Model />
    </React.Suspense>
  )
}
