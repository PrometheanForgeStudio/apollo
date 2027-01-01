"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { ScissorsIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"

import { studio, versionUrl } from "@workspace/studio-web/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import { failed } from "@workspace/studio-web/ui"

/** Whether this version put a separately built head on a body, so the join can be redone. */
export const canRecut = (v: VersionRecord) =>
  Boolean(v.artifacts["graft:report"])

type GraftReport = {
  head_region_percent?: [number, number]
  neck_cut_percent?: number | null
}

export function NeckCut({
  asset,
  record,
  onStarted,
}: {
  asset: string
  record: VersionRecord
  onStarted: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  const [open, setOpen] = React.useState(false)
  const [cut, setCut] = React.useState("")
  const [report, setReport] = React.useState<GraftReport | null>(null)
  const [busy, setBusy] = React.useState(false)
  const path = record.artifacts["graft:report"]?.path
  const value = Number(cut)

  React.useEffect(() => {
    if (!open || !path) return
    fetch(versionUrl(asset, record.version, path))
      .then((r) => (r.ok ? r.json() : null))
      .then(setReport)
      .catch(() => setReport(null))
  }, [open, path, asset, record.version])

  async function run() {
    setBusy(true)
    try {
      const started = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline,
          from_version: record.version,
          params: { graft_version: record.version, neck_cut: value },
        },
      })
      setOpen(false)
      onStarted(started.id)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <ScissorsIcon data-icon="inline-start" /> {t("neckCut.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>
              {t("neckCut.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>{t("neckCut.description")}</DialogDescription>
          </DialogHeader>
          {report?.head_region_percent ? (
            <p className="text-sm text-muted-foreground">
              {report.neck_cut_percent != null
                ? t("neckCut.headWasCut", {
                    from: report.head_region_percent[0],
                    to: report.head_region_percent[1],
                    cut: report.neck_cut_percent,
                  })
                : t("neckCut.headNoCut", {
                    from: report.head_region_percent[0],
                    to: report.head_region_percent[1],
                  })}
            </p>
          ) : null}
          <Input
            type="number"
            step="0.5"
            min={1}
            max={99}
            value={cut}
            onChange={(e) => setCut(e.target.value)}
            aria-label={t("neckCut.cutHeightLabel")}
            placeholder={t("neckCut.cutHeightPlaceholder")}
          />
          <Button
            className="w-fit"
            onClick={run}
            disabled={!(value > 0 && value < 100) || busy}
          >
            {t("neckCut.join")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
