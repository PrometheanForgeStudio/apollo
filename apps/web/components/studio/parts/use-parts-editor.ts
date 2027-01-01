import * as React from "react"

import { failed } from "@workspace/studio-web/ui"
import { studio, versionUrl } from "@workspace/studio-web/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import {
  described,
  picture,
  type Box,
  type Mode,
  type Part,
  type Placement,
  type Point,
  type Place,
} from "./model"

/** The parts being marked and placed on a version's picture, and drawing them. */
export function usePartsEditor({
  asset,
  record,
  onStarted,
}: {
  asset: string
  record: VersionRecord
  onStarted: (run: string) => void
}) {
  const [open, setOpen] = React.useState(false)
  const [parts, setParts] = React.useState<Part[]>([])
  const [name, setName] = React.useState("")
  const [describe, setDescribe] = React.useState("")
  const [box, setBox] = React.useState<Box>()
  const [picked, setPicked] = React.useState<string>()
  const [mode, setMode] = React.useState<Mode>("add")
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

  return {
    open,
    setOpen,
    parts,
    setParts,
    name,
    setName,
    describe,
    setDescribe,
    box,
    picked,
    setPicked,
    mode,
    setMode,
    size,
    setSize,
    busy,
    from,
    art,
    current,
    change,
    taken,
    down,
    drag,
    add,
    move,
    run,
  }
}

export type PartsEditor = ReturnType<typeof usePartsEditor>
