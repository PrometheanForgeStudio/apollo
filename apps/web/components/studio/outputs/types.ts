import type { Classification } from "@/lib/studio/types"

export type Kind = "views" | "uv" | "print" | "fidelity" | "gltf"
export type Checked = { report: unknown; images: string[]; at: number }
export type Converted = {
  name: string
  bytes: number
  licence: Classification
  warnings?: string[]
  format?: string
  arkit_checked?: boolean
  arkit_skipped?: string[]
  report?: FlattenReport
}
export type Made = {
  files: { name: string; bytes: number; made: number }[]
  reports: Partial<Record<Kind, { report: unknown; images: string[] }>>
}

export type PrintOptions = {
  process: string
  height_mm: string
  parts: string
  brim_mm: string
  supports: boolean
  slice: boolean
  against_version: string
  assembly: string
}

export type FlattenReport = {
  regions_flattened: number
  area_flattened_pct: number
  max_move_mm: number
  after: { open_edges: number; nonmanifold_edges: number }
}

export const CHECKS = ["views", "uv", "print", "fidelity", "gltf"] as const
export const FORMATS = [
  "glb",
  "web",
  "meshopt",
  "ktx2",
  "fbx",
  "usdz",
  "blend",
  "lods",
  "3mf",
  "stl",
  "stl-parts",
  "stl-flat",
  "coupon",
] as const
