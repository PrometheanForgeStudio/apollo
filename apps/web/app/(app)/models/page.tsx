"use client"

import Link from "next/link"

import { Card, CardContent } from "@workspace/ui/components/card"

import { StatusBadge } from "@/components/studio/badges"
import { Muted, PageTitle, Problem } from "@/components/studio/common"
import { fileUrl, useStudio } from "@/lib/studio/api"
import type { ModelSummary } from "@/lib/studio/types"
import "@/components/studio/studio.css"

export default function ModelsPage() {
  const { data, error } = useStudio<ModelSummary[]>("/models", 8000)
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title="Models" description="Kiln models under source-assets/models: builds, review sheets, notes and approval." />
      <Problem error={error} />
      {data?.length === 0 ? <Muted>No Kiln models found.</Muted> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {data?.map((m) => (
          <Card key={m.name} className="relative pt-0">
            <div className="checker aspect-[4/3] overflow-hidden rounded-t-xl">
              {m.thumbnail ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={fileUrl(m.thumbnail)} alt="" className="size-full object-contain" />
              ) : null}
            </div>
            <CardContent className="grid gap-2">
              <Link href={`/models/view/?name=${m.name}`} className="font-medium after:absolute after:inset-0">{m.name}</Link>
              <p className="line-clamp-2 text-xs text-muted-foreground">{m.brief}</p>
              <StatusBadge status={m.approved ? "approved" : "draft"} />
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
