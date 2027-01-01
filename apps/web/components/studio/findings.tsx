"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"

import { studio } from "@workspace/studio-web/api"
import { fixesFor, type Fix } from "@/lib/studio/fixes"
import type { Run, ValidationReport, VersionRecord } from "@/lib/studio/types"
import { done, failed } from "@workspace/studio-web/ui"
import { ValidationTable } from "@/components/studio/validation-table"

/** The checks, and under them what to do about each one that did not pass. */
export function Findings({
  asset,
  version,
  report,
  record,
  onNoted,
  onStarted,
}: {
  asset: string
  version: string
  report: ValidationReport
  /** The version, when it can still be changed. Without it only the advice shows. */
  record?: VersionRecord
  onNoted: () => void
  onStarted: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  const [busy, setBusy] = React.useState(false)
  const fixes = fixesFor(report)

  async function act(work: () => Promise<unknown>) {
    setBusy(true)
    try {
      await work()
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  const note = (fix: Fix) =>
    act(async () => {
      await studio(`/assets/${asset}/notes`, {
        method: "POST",
        body: { version, text: `${fix.label}: ${fix.found}. ${fix.how}` },
      })
      done(t("findings.added"))
      onNoted()
    })

  const run = (fix: Fix) =>
    act(async () => {
      const started = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: "change-3d",
          params: {
            change_version: version,
            script: fix.script,
            engine: record!.params.engine,
            max_triangles: record!.params.max_triangles,
            max_texture_px: record!.params.max_texture_px,
          },
        },
      })
      done(t("findings.queued"))
      onStarted(started.id)
    })

  return (
    <div className="grid gap-3">
      <ValidationTable report={report} />
      {fixes.map((fix) => (
        <div key={fix.id} className="grid gap-1 rounded-lg border p-2 text-sm">
          <p>
            <span className="font-medium">{fix.label}.</span> {fix.how}
          </p>
          {record ? (
            <div className="flex flex-wrap gap-1">
              {fix.script ? (
                <Button size="xs" disabled={busy} onClick={() => run(fix)}>
                  {t("findings.prepare")}
                </Button>
              ) : null}
              <Button
                size="xs"
                variant="outline"
                disabled={busy}
                onClick={() => note(fix)}
              >
                {t("findings.addNote")}
              </Button>
            </div>
          ) : null}
        </div>
      ))}
    </div>
  )
}
