"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { WrenchIcon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { studio, versionUrl } from "@workspace/studio-web/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import { Choice, Muted, failed } from "@workspace/studio-web/ui"
import { GlbView } from "@workspace/studio-web/files/file-preview"

const MODES = ["repaint", "fill", "smooth"] as const
// The share of the model's height each brush covers; the same numbers as the pipeline's.
const SIZES = { small: 0.012, medium: 0.025, large: 0.045 }
type Size = keyof typeof SIZES
type Mode = (typeof MODES)[number]
type Spot = { mode: Mode; size: Size; point: [number, number, number] }

/** Whether this version's mesh can be repaired spot by spot. */
export const canFix = (v: VersionRecord) =>
  ["prop-3d", "character-3d"].includes(v.pipeline) &&
  Boolean(v.artifacts["process:mesh"] && v.artifacts["process:report"])

export function SpotFix({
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
  const [spots, setSpots] = React.useState<Spot[]>([])
  const painted = Boolean(record.artifacts["source:cameras"])
  const [mode, setMode] = React.useState<Mode>(painted ? "repaint" : "fill")
  const [size, setSize] = React.useState<Size>("medium")
  const [busy, setBusy] = React.useState(false)
  const mesh = record.artifacts["process:mesh"]
  if (!mesh) return null

  async function apply() {
    setBusy(true)
    try {
      const text = spots
        .map((s) =>
          [s.mode, ...s.point.map((n) => n.toFixed(4)), s.size].join(",")
        )
        .join("; ")
      const run = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline,
          from_version: record.version,
          params: { fix_version: record.version, spots: text },
        },
      })
      setOpen(false)
      setSpots([])
      onStarted(run.id)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <WrenchIcon data-icon="inline-start" /> {t("spotFix.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {t("spotFix.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>
              {t("spotFix.description", { version: record.version })}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-wrap gap-2">
            <Choice
              value={mode}
              choices={MODES.filter((m) => painted || m !== "repaint").map(
                (m) => ({ value: m, label: t(`spotFix.modes.${m}`) })
              )}
              onChange={(v) => setMode(v as Mode)}
            />
            <Choice
              value={size}
              choices={(Object.keys(SIZES) as Size[]).map((v) => ({
                value: v,
                label: t(`spotFix.brushes.${v}`),
              }))}
              onChange={(v) => setSize(v as Size)}
            />
          </div>
          <GlbView
            src={versionUrl(asset, record.version, mesh.path)}
            className="h-[55vh]"
            marks={spots.map((s) => ({ point: s.point, size: SIZES[s.size] }))}
            onPick={(point) =>
              setSpots((all) => [...all, { mode, size, point }])
            }
          />
          {spots.length ? (
            <ul className="flex flex-wrap gap-2">
              {spots.map((s, i) => (
                <li key={i}>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setSpots(spots.filter((_, j) => j !== i))}
                    aria-label={t("spotFix.removeSpot", { number: i + 1 })}
                  >
                    {i + 1}. {t(`spotFix.modes.${s.mode}`)},{" "}
                    {t(`spotFix.sizes.${s.size}`)}{" "}
                    <XIcon data-icon="inline-end" />
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <Muted>{t("spotFix.none")}</Muted>
          )}
          <Button
            className="w-fit"
            onClick={apply}
            disabled={!spots.length || busy}
          >
            {t("spotFix.apply")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
