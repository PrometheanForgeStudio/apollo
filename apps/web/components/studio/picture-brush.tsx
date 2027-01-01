"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { BrushIcon } from "lucide-react"

import { Slider } from "@workspace/ui/components/slider"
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
import { Choice, Muted, failed } from "@workspace/studio-web/ui"

type Side = "front" | "back"

/** The picture as it stands on this version: the last brushed one, else the original. */
function picture(v: VersionRecord, side: Side) {
  const brushed = Object.keys(v.artifacts)
    .filter((k) => new RegExp(`^brush-${side}-\\d+:image$`).test(k))
    .sort((a, b) => Number(a.split(/[-:]/)[2]) - Number(b.split(/[-:]/)[2]))
    .at(-1)
  if (brushed) return v.artifacts[brushed]
  return side === "front"
    ? v.artifacts["reference:source"]
    : (v.artifacts["back:image"] ?? v.artifacts["back:source"])
}

/** Whether this version was made from a picture that can still be changed. */
export const canBrush = (v: VersionRecord) =>
  ["prop-3d", "character-3d"].includes(v.pipeline) &&
  Boolean(picture(v, "front"))

export function PictureBrush({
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
  const [side, setSide] = React.useState<Side>("front")
  const [size, setSize] = React.useState(48)
  const [text, setText] = React.useState("")
  const [painted, setPainted] = React.useState(false)
  const [busy, setBusy] = React.useState(false)
  const shown = React.useRef<HTMLCanvasElement>(null)
  const mask = React.useRef<HTMLCanvasElement | null>(null)
  const last = React.useRef<[number, number] | null>(null)
  const art = picture(record, side)

  // Called when the picture has loaded: both canvases take its own size, so a stroke lands on
  // the same pixels whatever size it is shown at.
  function prepare(image: HTMLImageElement) {
    const view = shown.current
    if (!view) return
    const hidden = document.createElement("canvas")
    for (const c of [view, hidden]) {
      c.width = image.naturalWidth
      c.height = image.naturalHeight
    }
    const m = hidden.getContext("2d")!
    m.fillStyle = "#000"
    m.fillRect(0, 0, hidden.width, hidden.height)
    mask.current = hidden
    setPainted(false)
  }

  function stroke(e: React.PointerEvent<HTMLCanvasElement>) {
    const view = shown.current
    if (!view || !mask.current) return
    const box = view.getBoundingClientRect()
    const to: [number, number] = [
      ((e.clientX - box.left) * view.width) / box.width,
      ((e.clientY - box.top) * view.height) / box.height,
    ]
    const from = last.current ?? to
    for (const [canvas, colour] of [
      [view, "#ff3b30"],
      [mask.current, "#fff"],
    ] as const) {
      const g = canvas.getContext("2d")!
      g.strokeStyle = colour
      g.lineWidth = (size * view.width) / 1024
      g.lineCap = g.lineJoin = "round"
      g.beginPath()
      g.moveTo(...from)
      g.lineTo(...to)
      g.stroke()
    }
    last.current = to
    setPainted(true)
  }

  function clear() {
    const view = shown.current
    const hidden = mask.current
    if (!view || !hidden) return
    view.getContext("2d")!.clearRect(0, 0, view.width, view.height)
    hidden.getContext("2d")!.fillRect(0, 0, hidden.width, hidden.height)
    setPainted(false)
  }

  async function run() {
    setBusy(true)
    try {
      const blob = await new Promise<Blob>((ok, no) =>
        mask.current!.toBlob(
          (b) => (b ? ok(b) : no(new Error(t("pictureBrush.noMask")))),
          "image/png"
        )
      )
      const { path } = await studio<{ path: string }>(
        "/uploads?name=brush-mask.png",
        {
          method: "PUT",
          file: new File([blob], "brush-mask.png", { type: "image/png" }),
        }
      )
      // A version keeps them as a list; one typed into the form may still be text.
      const saved: unknown = record.params.brushes
      const before = (
        typeof saved === "string" ? JSON.parse(saved || "[]") : (saved ?? [])
      ) as object[]
      const started = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline,
          from_version: record.version,
          params: {
            brushes: JSON.stringify([
              ...before,
              { on: side, mask: path, text },
            ]),
            fix_version: "",
            spots: "",
          },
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
        <BrushIcon data-icon="inline-start" /> {t("pictureBrush.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {t("pictureBrush.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>
              {t("pictureBrush.description")}
            </DialogDescription>
          </DialogHeader>
          {picture(record, "back") ? (
            <Choice
              value={side}
              choices={[
                { value: "front", label: t("pictureBrush.front") },
                { value: "back", label: t("pictureBrush.back") },
              ]}
              onChange={(v) => setSide(v as Side)}
            />
          ) : null}
          {art ? (
            <div className="checker relative mx-auto w-fit">
              {/* eslint-disable-next-line @next/next/no-img-element -- a version's own file, shown as it is */}
              <img
                key={art.path}
                src={versionUrl(asset, record.version, art.path)}
                alt={
                  side === "front"
                    ? t("pictureBrush.frontAlt")
                    : t("pictureBrush.backAlt")
                }
                onLoad={(e) => prepare(e.currentTarget)}
                className="block max-h-[55vh]"
              />
              <canvas
                ref={shown}
                className="absolute inset-0 size-full cursor-crosshair touch-none opacity-50"
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId)
                  last.current = null
                  stroke(e)
                }}
                onPointerMove={(e) => last.current && stroke(e)}
                onPointerUp={() => (last.current = null)}
                onPointerCancel={() => (last.current = null)}
              />
            </div>
          ) : (
            <Muted>{t("pictureBrush.none")}</Muted>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-xs">
              {t("pictureBrush.brushSize")}
              <Slider
                min={12}
                max={160}
                value={[size]}
                onValueChange={(value) =>
                  setSize(Array.isArray(value) ? value[0]! : value)
                }
                aria-label={t("pictureBrush.brushSize")}
                className="data-horizontal:w-40"
              />
            </label>
            <Button variant="ghost" size="sm" onClick={clear}>
              {t("pictureBrush.clear")}
            </Button>
          </div>
          <Input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={500}
            aria-label={t("pictureBrush.whatLabel")}
            placeholder={t("pictureBrush.whatPlaceholder")}
          />
          <Button
            className="w-fit"
            onClick={run}
            disabled={!painted || !text.trim() || busy}
          >
            {t("pictureBrush.draw")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
