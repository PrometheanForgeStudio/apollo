"use client"

import * as React from "react"
import Link from "next/link"

import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"

import { Muted, PageTitle, Problem } from "@/components/studio/common"
import { DecideButtons, DecideDialog, type Deciding } from "@/components/studio/gates"
import { assetHref, useStudio } from "@/lib/studio/api"
import type { Gate } from "@/lib/studio/types"

export default function ReviewsPage() {
  const { data, error, reload } = useStudio<{ pending: Gate[] }>("/reviews", 5000)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title="Reviews" description="Pipeline stages waiting for your decision before an asset can move on." />
      <Problem error={error} />
      {data?.pending.length === 0 ? <Muted>Nothing is waiting on you.</Muted> : null}
      {data?.pending.map((g) => (
        <Card key={`${g.asset}/${g.version}/${g.stage_id}`}>
          <CardHeader>
            <CardTitle className="text-sm">{g.asset_name} · {g.version}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm">
              Stage <span className="font-mono">{g.stage_id}</span>, gate {g.when} it runs.{" "}
              <Link href={assetHref(g.asset, { v: g.version })} className="underline underline-offset-4">Look at the asset first</Link>
            </p>
            <DecideButtons onDecide={(approve) => setGate({ asset: g.asset, version: g.version, stage: g.stage_id, approve })} />
          </CardContent>
        </Card>
      ))}
      <DecideDialog gate={gate} onClose={() => setGate(null)} onDecided={reload} />
    </div>
  )
}
