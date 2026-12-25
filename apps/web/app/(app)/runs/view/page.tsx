"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"

import { Muted, PageTitle } from "@/components/studio/common"
import { RunView } from "@/components/studio/run-view"

function FromQuery() {
  const id = useSearchParams().get("id")
  return id && /^[0-9a-f]{32}$/.test(id) ? <RunView key={id} id={id} /> : <Muted>No such run.</Muted>
}

export default function RunPage() {
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title="Run" />
      <React.Suspense>
        <FromQuery />
      </React.Suspense>
    </div>
  )
}
