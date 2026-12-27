"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  ArrowDownIcon,
  ArrowUpIcon,
  BlocksIcon,
  CrosshairIcon,
  XIcon,
} from "lucide-react"

import { Checkbox } from "@workspace/ui/components/checkbox"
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

import { studio, versionUrl } from "@/lib/studio/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import { Muted, failed } from "./common"

type Point = [number, number]
type Box = [number, number, number, number]
type Place = { cx: number; cy: number; size: number; angle: number }
/** A part to draw on its own. With `place` it has been drawn and sits on the picture. */
type Part = {
  name: string
  box: Box
  describe?: string
  seed?: number
  pivot?: Point
  place?: Place
  drawn?: { path: string; width: number; height: number }
  again?: boolean
}
type Placement = {
  parts: (Place & {
    name: string
    box: Box
    width: number
    height: number
    pivot?: Point
  })[]
}

/** The one cut-out picture a 2D version was made from, if it has exactly one. */
const picture = (v: VersionRecord) =>
  v.artifacts["base:picture"] ??
  (v.artifacts["cutout-2:image"] ? undefined : v.artifacts["cutout-1:image"])

export const canMakeParts = (v: VersionRecord) =>
  v.pipeline === "sprite-2d" &&
  v.params.style !== "pixel" &&
  Boolean(picture(v))

const described = (v: VersionRecord): Record<string, string | undefined> => {
  const parts: unknown = v.params.parts
  try {
    const list = (
      typeof parts === "string" ? JSON.parse(parts || "[]") : (parts ?? [])
    ) as Part[]
    return Object.fromEntries(list.map((p) => [p.name, p.describe]))
  } catch {
    return {}
  }
}

export function AnimationParts({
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
  const [parts, setParts] = React.useState<Part[]>([])
  const [name, setName] = React.useState("")
  const [describe, setDescribe] = React.useState("")
  const [box, setBox] = React.useState<Box>()
  const [picked, setPicked] = React.useState<string>()
  const [mode, setMode] = React.useState<"add" | "move" | "pivot">("add")
  const [size, setSize] = React.useState<Point>([1, 1])
  const [busy, setBusy] = React.useState(false)
  const from = React.useRef<{ at: Point; place?: Place } | null>(null)
  const art = picture(record)
  const placed = record.artifacts["place:placement"]

  // A version that already has parts opens on them, where they were put.
  React.useEffect(() => {
    if (!open || !placed) return
    let cancelled = false
    fetch(versionUrl(asset, record.version, placed.path))
      .then((r) => r.json() as Promise<Placement>)
      .then((data) => {
        if (cancelled) return
        const text = described(record)
        setParts(
          data.parts.map((p) => ({
            name: p.name,
            box: p.box,
            describe: text[p.name],
            pivot: p.pivot,
            place: { cx: p.cx, cy: p.cy, size: p.size, angle: p.angle },
            drawn: {
              path: record.artifacts[`place:${p.name}`]!.path,
              width: p.width,
              height: p.height,
            },
          }))
        )
        setPicked(data.parts[0]?.name)
        setMode("move")
      })
      .catch(failed)
    return () => {
      cancelled = true
    }
  }, [open, placed, asset, record])

  if (!art) return null

  const current = parts.find((p) => p.name === picked)
  const change = (partName: string, next: Partial<Part>) =>
    setParts((list) =>
      list.map((p) => (p.name === partName ? { ...p, ...next } : p))
    )
  const taken = parts.some((p) => p.name === name.trim().toLowerCase())

  function where(e: React.PointerEvent<SVGSVGElement>): Point {
    const shown = e.currentTarget.getBoundingClientRect()
    const share = (v: number) =>
      Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000
    return [
      share((e.clientX - shown.left) / shown.width),
      share((e.clientY - shown.top) / shown.height),
    ]
  }

  function down(e: React.PointerEvent<SVGSVGElement>) {
    e.currentTarget.setPointerCapture(e.pointerId)
    const at = where(e)
    if (mode === "pivot" && current) {
      change(current.name, { pivot: at })
      setMode(current.place ? "move" : "add")
    } else
      from.current = { at, place: mode === "move" ? current?.place : undefined }
  }

  function drag(e: React.PointerEvent<SVGSVGElement>) {
    const start = from.current
    if (!start) return
    const to = where(e)
    if (mode === "add") {
      const [a, b] = start.at
      setBox([
        Math.min(a, to[0]),
        Math.min(b, to[1]),
        Math.max(a, to[0]),
        Math.max(b, to[1]),
      ])
    } else if (start.place && current) {
      change(current.name, {
        place: {
          ...start.place,
          cx: start.place.cx + to[0] - start.at[0],
          cy: start.place.cy + to[1] - start.at[1],
        },
      })
    }
  }

  function add() {
    const partName = name.trim().toLowerCase()
    setParts([
      ...parts,
      { name: partName, box: box!, describe: describe.trim() || undefined },
    ])
    setPicked(partName)
    setBox(undefined)
    setName("")
    setDescribe("")
  }

  function move(index: number, by: number) {
    const list = [...parts]
    const [one] = list.splice(index, 1)
    list.splice(index + by, 0, one!)
    setParts(list)
  }

  async function run() {
    setBusy(true)
    try {
      const wanted = parts.map((p) => ({
        name: p.name,
        box: p.box,
        describe: p.describe,
        pivot: p.pivot,
        // A part already drawn is reused where it was put, unless it is to be drawn again.
        ...(p.drawn && !p.again
          ? { from: record.version, place: p.place }
          : { seed: p.again ? Math.floor(Math.random() * 1e6) : p.seed }),
      }))
      const started = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline,
          from_version: record.version,
          params: {
            parts_version: record.version,
            parts: JSON.stringify(wanted),
            svg: "yes",
            split: "no",
            variations: 1,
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

  const [W, H] = size
  const dot = Math.max(W, H) / 140
  const rect = (b: Box) => ({
    x: b[0] * W,
    y: b[1] * H,
    width: (b[2] - b[0]) * W,
    height: (b[3] - b[1]) * H,
  })
  const anyDrawn = parts.some((p) => p.drawn)

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <BlocksIcon data-icon="inline-start" /> {t("animationParts.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {t("animationParts.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>
              {t("animationParts.description")}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={mode === "add" ? "default" : "outline"}
              size="sm"
              onClick={() => setMode("add")}
            >
              {t("animationParts.addAPart")}
            </Button>
            {anyDrawn ? (
              <Button
                variant={mode === "move" ? "default" : "outline"}
                size="sm"
                onClick={() => setMode("move")}
              >
                {t("animationParts.moveParts")}
              </Button>
            ) : null}
          </div>
          <div className="checker relative mx-auto w-fit">
            {/* eslint-disable-next-line @next/next/no-img-element -- a version's own file, shown as it is */}
            <img
              src={versionUrl(asset, record.version, art.path)}
              alt={t("animationParts.wholePicture")}
              onLoad={(e) =>
                setSize([
                  e.currentTarget.naturalWidth,
                  e.currentTarget.naturalHeight,
                ])
              }
              className={`block max-h-[55vh] ${anyDrawn ? "opacity-25" : ""}`}
            />
            <svg
              viewBox={`0 0 ${W} ${H}`}
              className="absolute inset-0 size-full cursor-crosshair touch-none"
              onPointerDown={down}
              onPointerMove={drag}
              onPointerUp={() => (from.current = null)}
              onPointerCancel={() => (from.current = null)}
            >
              {parts.map((p) => {
                if (!p.drawn || !p.place) return null
                const long = p.place.size * Math.max(W, H)
                const width =
                  (p.drawn.width * long) /
                  Math.max(p.drawn.width, p.drawn.height)
                const height =
                  (p.drawn.height * long) /
                  Math.max(p.drawn.width, p.drawn.height)
                const cx = p.place.cx * W
                const cy = p.place.cy * H
                return (
                  <image
                    key={p.name}
                    href={versionUrl(asset, record.version, p.drawn.path)}
                    x={cx - width / 2}
                    y={cy - height / 2}
                    width={width}
                    height={height}
                    transform={`rotate(${-p.place.angle} ${cx} ${cy})`}
                    opacity={p.again ? 0.3 : 1}
                  />
                )
              })}
              {parts.map((p) => (
                <g key={p.name}>
                  {!p.drawn ? (
                    <rect
                      {...rect(p.box)}
                      fill="rgba(59,130,246,0.12)"
                      stroke="#3b82f6"
                      strokeWidth={dot / 2}
                    />
                  ) : null}
                  {!p.drawn ? (
                    <text
                      x={p.box[0] * W + dot}
                      y={p.box[1] * H + dot * 4}
                      fontSize={dot * 3.5}
                      fill="#1d4ed8"
                    >
                      {p.name}
                    </text>
                  ) : null}
                  {p.pivot && p.name === picked ? (
                    <circle
                      cx={p.pivot[0] * W}
                      cy={p.pivot[1] * H}
                      r={dot}
                      fill="#f59e0b"
                      stroke="#000"
                      strokeWidth={dot / 4}
                    />
                  ) : null}
                </g>
              ))}
              {box ? (
                <rect
                  {...rect(box)}
                  fill="none"
                  stroke="#22c55e"
                  strokeWidth={dot / 2}
                  strokeDasharray={`${dot * 2} ${dot}`}
                />
              ) : null}
            </svg>
          </div>
          {mode === "add" ? (
            <div className="flex flex-wrap items-center gap-2">
              <Input
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={40}
                aria-label={t("animationParts.partName")}
                placeholder={t("animationParts.partNamePlaceholder")}
                className="w-48"
              />
              <Input
                value={describe}
                onChange={(e) => setDescribe(e.target.value)}
                maxLength={300}
                aria-label={t("animationParts.whatToDraw")}
                placeholder={t("animationParts.whatToDrawPlaceholder")}
                className="min-w-56 flex-1"
              />
              <Button
                variant="outline"
                onClick={add}
                disabled={
                  !box ||
                  box[2] - box[0] < 0.02 ||
                  box[3] - box[1] < 0.02 ||
                  !name.trim() ||
                  taken
                }
              >
                {t("animationParts.addPart")}
              </Button>
            </div>
          ) : null}
          {mode === "move" && current?.place ? (
            <div className="flex flex-wrap items-center gap-4 text-xs">
              <Muted>
                {t("animationParts.dragToMove", { name: current.name })}
              </Muted>
              <label className="flex items-center gap-2">
                {t("animationParts.size")}
                <Slider
                  min={0.02}
                  max={1.5}
                  step={0.005}
                  value={[current.place.size]}
                  onValueChange={(value) =>
                    change(current.name, {
                      place: {
                        ...current.place!,
                        size: Array.isArray(value) ? value[0]! : value,
                      },
                    })
                  }
                  aria-label={t("animationParts.size")}
                  className="w-32"
                />
              </label>
              <label className="flex items-center gap-2">
                {t("animationParts.angle")}
                <Slider
                  min={-180}
                  max={180}
                  step={1}
                  value={[current.place.angle]}
                  onValueChange={(value) =>
                    change(current.name, {
                      place: {
                        ...current.place!,
                        angle: Array.isArray(value) ? value[0]! : value,
                      },
                    })
                  }
                  aria-label={t("animationParts.angle")}
                  className="w-32"
                />
              </label>
              <label className="flex items-center gap-2">
                <Checkbox
                  checked={current.again ?? false}
                  onCheckedChange={(checked) =>
                    change(current.name, { again: checked })
                  }
                />
                {t("animationParts.drawAgain")}
              </label>
            </div>
          ) : null}
          <ul className="grid gap-1">
            {parts.map((p, i) => (
              <li key={p.name} className="flex items-center gap-1 text-sm">
                <Button
                  variant={p.name === picked ? "secondary" : "ghost"}
                  size="sm"
                  className="min-w-32 justify-start font-mono text-xs"
                  onClick={() => setPicked(p.name)}
                >
                  {p.name}
                </Button>
                <Button
                  variant={
                    mode === "pivot" && p.name === picked ? "default" : "ghost"
                  }
                  size="sm"
                  onClick={() => {
                    setPicked(p.name)
                    setMode("pivot")
                  }}
                >
                  <CrosshairIcon data-icon="inline-start" />{" "}
                  {mode === "pivot" && p.name === picked
                    ? t("animationParts.clickJoint")
                    : p.pivot
                      ? t("animationParts.movePivot")
                      : t("animationParts.setPivot")}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("animationParts.layUnder")}
                  onClick={() => move(i, -1)}
                  disabled={i === 0}
                >
                  <ArrowUpIcon />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("animationParts.layOver")}
                  onClick={() => move(i, 1)}
                  disabled={i === parts.length - 1}
                >
                  <ArrowDownIcon />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("animationParts.removePart")}
                  onClick={() =>
                    setParts(parts.filter((q) => q.name !== p.name))
                  }
                >
                  <XIcon />
                </Button>
              </li>
            ))}
          </ul>
          <Button
            className="w-fit"
            onClick={run}
            disabled={!parts.length || busy}
          >
            {anyDrawn
              ? t("animationParts.saveVersion")
              : t("animationParts.drawParts")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
