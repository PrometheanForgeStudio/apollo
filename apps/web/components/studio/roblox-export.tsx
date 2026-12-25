"use client"

import * as React from "react"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Muted, done, failed } from "@/components/studio/common"
import { studio } from "@/lib/studio/api"

type Report = {
  folder: string
  passed: boolean
  models: {
    name: string
    triangles: number
    size_studs: number[] | null
    checks: { level: "pass" | "warn" | "fail" | "note"; text: string }[]
  }[]
}

const TONE = { pass: "text-muted-foreground", note: "", warn: "text-amber-600 dark:text-amber-300", fail: "text-destructive" }

export function RobloxExport({ asset, version, to }: { asset: string; version: string; to: string }) {
  const [height, setHeight] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const [report, setReport] = React.useState<Report | null>(null)

  async function write() {
    setBusy(true)
    setReport(null)
    try {
      const body = { version, to, height_studs: height ? Number(height) : null }
      const out = await studio<Report>(`/assets/${asset}/roblox`, { method: "POST", body })
      setReport(out)
      done("Roblox copy written", out.folder)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-1.5">
      <Muted>
        Roblox: a new folder inside the destination with the model sized in studs, PNG maps, a check against Roblox&apos;s
        limits and import steps. Animations are left out, because Roblox cannot play this skeleton&apos;s moves.
      </Muted>
      <div className="flex flex-wrap gap-2">
        <Input type="number" min={0.05} max={2048} step="any" value={height} onChange={(e) => setHeight(e.target.value)} placeholder="Height in studs (optional)" aria-label="Height in studs" className="w-56" />
        <Button variant="outline" onClick={write} disabled={!to || busy}>{busy ? "Exporting…" : "Export for Roblox"}</Button>
      </div>
      {report?.models.map((model) => (
        <div key={model.name} className="rounded-lg bg-muted/40 p-3 text-xs">
          <p className="font-medium">
            {model.name}: {model.triangles.toLocaleString()} triangles
            {model.size_studs ? `, ${model.size_studs.join(" × ")} studs` : ""}
          </p>
          {model.checks.map((check) => <p key={check.text} className={TONE[check.level]}>{check.level}: {check.text}</p>)}
        </div>
      ))}
    </div>
  )
}
