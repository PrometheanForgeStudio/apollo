import type { VersionRecord } from "@/lib/studio/types"

export type Point = [number, number]
export type Box = [number, number, number, number]
export type Place = { cx: number; cy: number; size: number; angle: number }
/** A part to draw on its own. With `place` it has been drawn and sits on the picture. */
export type Part = {
  name: string
  box: Box
  describe?: string
  seed?: number
  pivot?: Point
  place?: Place
  drawn?: { path: string; width: number; height: number }
  again?: boolean
}
export type Placement = {
  parts: (Place & {
    name: string
    box: Box
    width: number
    height: number
    pivot?: Point
  })[]
}

export type Mode = "add" | "move" | "pivot"

/** The one cut-out picture a 2D version was made from, if it has exactly one. */
export const picture = (v: VersionRecord) =>
  v.artifacts["base:picture"] ??
  (v.artifacts["cutout-2:image"] ? undefined : v.artifacts["cutout-1:image"])

export const canMakeParts = (v: VersionRecord) =>
  v.pipeline === "sprite-2d" &&
  v.params.style !== "pixel" &&
  Boolean(picture(v))

export const described = (
  v: VersionRecord
): Record<string, string | undefined> => {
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
