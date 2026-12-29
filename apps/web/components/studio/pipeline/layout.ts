import type { Edge } from "@xyflow/react"

import type {
  Approval,
  Artifact,
  PlanRow,
  StageState,
} from "@/lib/studio/types"
import { COLOUR, kindOf } from "./kinds"
import type { Picture, Port } from "./types"

export const WIDTH = 224
const COLUMN = WIDTH + 80
const GAP = 24
export const PORT = 18

/** The pictures on a stage's card: none before it is done, unless a gate waits on it. */
export function onCard(
  row: PlanRow,
  artifacts: Record<string, Artifact>,
  state: StageState | undefined,
  waits: boolean
) {
  return waits || state?.status === "completed"
    ? pictures(row, artifacts, waits)
    : []
}

/** The sounds on a stage's card: the first two of what it made. */
export const heard = (row: PlanRow, artifacts: Record<string, Artifact>) =>
  Object.values(artifacts)
    .filter((a) => a.stage === row.id && a.kind.startsWith("audio."))
    .slice(0, 2)

/** What the stage drew; for a gate that waits before it, what it is about to be made from. */
function pictures(
  row: PlanRow,
  artifacts: Record<string, Artifact>,
  waits: boolean
): Picture[] {
  const refs: [string, string][] =
    waits && row.approval === "before"
      ? Object.entries(row.inputs ?? {})
      : Object.keys(artifacts)
          .filter((ref) => artifacts[ref]!.stage === row.id)
          .map((ref) => [ref.split(":")[1]!, ref])
  return refs.flatMap(([name, ref]) => {
    const art = artifacts[ref]
    return art?.kind.startsWith("image.") ? [{ name, path: art.path }] : []
  })
}

/** What a stage reads, by port. Packaging records no input, only the file it packs. */
function reads(row: PlanRow): [string, string][] {
  const wired = Object.entries(row.inputs ?? {})
  const main = row.params?.main
  // The port takes the file's own name, "mesh" say.
  return wired.length || typeof main !== "string"
    ? wired
    : [[main.split(":")[1]!, main]]
}

/** A column per step of the longest chain that leads to a stage; stages in the same column stack. */
export function layout(
  plan: PlanRow[],
  artifacts: Record<string, Artifact>,
  stages: Record<string, StageState> | undefined,
  approvals: Approval[]
) {
  const depth = new Map<string, number>()
  const bottom = new Map<number, number>()
  const source = (ref: string) => ref.split(":")[0]!
  // A stage that records no input still runs after the one listed before it.
  const after = (row: PlanRow, i: number) => {
    const wired = Object.values(row.inputs ?? {}).map(source)
    return wired.length || i === 0 ? wired : [plan[i - 1]!.id]
  }
  const places = plan.map((row, i) => {
    const inputs: Port[] = reads(row).map(([name, ref]) => ({
      name,
      kind: kindOf(ref, name, artifacts),
      wired: true,
    }))
    const outputs = new Map<string, Port>()
    for (const other of plan)
      for (const [port, ref] of reads(other))
        if (source(ref) === row.id) {
          const name = ref.split(":")[1]!
          outputs.set(name, {
            name,
            kind: kindOf(ref, port, artifacts),
            wired: true,
          })
        }
    // A result nothing takes shows as a hollow port.
    for (const [ref, art] of Object.entries(artifacts)) {
      const name = ref.split(":")[1]!
      const kind = kindOf(ref, name, artifacts)
      if (
        art.stage === row.id &&
        !outputs.has(name) &&
        (kind === "mesh" || kind === "image" || kind === "audio")
      )
        outputs.set(name, { name, kind, wired: false })
    }
    const x = Math.max(
      0,
      ...after(row, i).map((id) => (depth.get(id) ?? -1) + 1)
    )
    const y = bottom.get(x) ?? 0
    depth.set(row.id, x)
    const waits = approvals.some(
      (a) => a.stage_id === row.id && a.state === "pending"
    )
    const drawn = onCard(row, artifacts, stages?.[row.id], waits).slice(0, 4)
    // The card's height: its text, a gate's badge, a copy's badge, its ports, its pictures and a
    // decision.
    const height =
      (waits ? 40 : 0) +
      Math.ceil(drawn.length / 2) * 104 +
      heard(row, artifacts).length * 36 +
      80 +
      (row.approval ? 24 : 0) +
      24 +
      PORT * Math.max(inputs.length, outputs.size)
    bottom.set(x, y + height + GAP)
    return {
      row,
      inputs,
      outputs: [...outputs.values()],
      position: { x: x * COLUMN, y },
    }
  })
  const edges: Edge[] = plan.flatMap((row, i) => {
    const data: Edge[] = reads(row)
      .filter(([, ref]) => depth.has(source(ref)))
      .map(([port, ref]) => ({
        id: `${ref}>${row.id}:${port}`,
        source: source(ref),
        sourceHandle: ref.split(":")[1],
        target: row.id,
        targetHandle: port,
        style: {
          stroke: COLOUR[kindOf(ref, port, artifacts)],
          strokeWidth: 2,
        },
      }))
    if (Object.keys(row.inputs ?? {}).length || i === 0) return data
    // Dashed: the order only, nothing handed over.
    return [
      ...data,
      {
        id: `${plan[i - 1]!.id}>${row.id}`,
        source: plan[i - 1]!.id,
        sourceHandle: "order",
        target: row.id,
        targetHandle: "order",
        style: { strokeDasharray: "4 4" },
      },
    ]
  })
  return { places, edges }
}
