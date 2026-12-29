"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  Background,
  Controls,
  type Edge,
  Handle,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"

import { Badge } from "@workspace/ui/components/badge"
import { cn } from "@workspace/ui/lib/utils"

import type { Approval, PlanRow, StageState } from "@/lib/studio/types"
import { ApprovalChip, CopiedFrom, STAGE_ICON } from "./panels"

const WIDTH = 224
const COLUMN = WIDTH + 64
const ROW = 152

type StageNode = Node<
  { row: PlanRow; state?: StageState; gate?: Approval },
  "stage"
>

/** A column per step of the longest chain that leads to a stage; stages in the same column stack. */
function layout(plan: PlanRow[]) {
  const depth = new Map<string, number>()
  const used = new Map<number, number>()
  const reads = (row: PlanRow) => [
    ...new Set(
      Object.values(row.inputs ?? {}).map((ref) => ref.split(":")[0]!)
    ),
  ]
  // A stage that records no input (packaging) still runs after the one listed before it.
  const sources = (row: PlanRow, i: number) =>
    reads(row).length || i === 0 ? reads(row) : [plan[i - 1]!.id]
  // The plan lists a stage after everything it reads.
  const places = plan.map((row, i) => {
    const x = Math.max(
      0,
      ...sources(row, i).map((id) => (depth.get(id) ?? -1) + 1)
    )
    const y = used.get(x) ?? 0
    depth.set(row.id, x)
    used.set(x, y + 1)
    return { row, position: { x: x * COLUMN, y: y * ROW } }
  })
  // Dashed: the order only, nothing handed over.
  const edges: Edge[] = plan.flatMap((row, i) =>
    sources(row, i)
      .filter((id) => depth.has(id))
      .map((id) => ({
        id: `${id}>${row.id}`,
        source: id,
        target: row.id,
        style: reads(row).length ? undefined : { strokeDasharray: "4 4" },
      }))
  )
  return { places, edges }
}

function StageCard({ data: { row, state, gate } }: NodeProps<StageNode>) {
  const { t } = useTranslation("studio")
  const status = state?.status ?? (row.skip_reason ? "skipped" : "pending")
  const why = state?.error ?? state?.reason ?? row.skip_reason
  return (
    <div
      className={cn(
        "grid gap-1 rounded-lg border bg-card p-3 text-card-foreground shadow-sm",
        status === "awaiting-approval" && "border-amber-500",
        (status === "failed" || status === "rejected") && "border-destructive"
      )}
      style={{ width: WIDTH }}
      title={why}
    >
      <Handle type="target" position={Position.Left} />
      <div className="flex items-start gap-2 text-sm">
        <span className="pt-0.5">{STAGE_ICON[status]}</span>
        <span className="line-clamp-2 font-medium">{row.title}</span>
      </div>
      <span className="truncate font-mono text-xs text-muted-foreground">
        {row.provider_name ?? row.provider}
      </span>
      <CopiedFrom state={state} />
      {row.approval && gate ? (
        <ApprovalChip state={gate.state} when={row.approval} />
      ) : row.approval ? (
        <Badge variant="outline" className="text-[10px] text-muted-foreground">
          {t(
            row.approval === "before"
              ? "panels.asksApprovalBefore"
              : "panels.asksApprovalAfter"
          )}
        </Badge>
      ) : null}
      <Handle type="source" position={Position.Right} />
    </div>
  )
}

const NODE_TYPES = { stage: StageCard }

/** The same plan as `StageTimeline`, drawn as a graph. Read only: gates are decided in the list. */
export function PipelineCanvas({
  plan,
  stages,
  approvals = [],
}: {
  plan: PlanRow[]
  stages?: Record<string, StageState>
  approvals?: Approval[]
}) {
  const { t } = useTranslation("studio")
  const { places, edges } = React.useMemo(() => layout(plan), [plan])
  const nodes: StageNode[] = places.map(({ row, position }) => ({
    id: row.id,
    type: "stage",
    position,
    data: {
      row,
      state: stages?.[row.id],
      gate: approvals.find((a) => a.stage_id === row.id),
    },
  }))
  return (
    <div
      role="group"
      aria-label={t("assetViewPage.canvasLabel")}
      className="h-[70vh] overflow-hidden rounded-lg border"
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        fitView
        // Small enough to see the shape, large enough to read; the rest is a drag away.
        fitViewOptions={{ minZoom: 0.6, maxZoom: 1 }}
        minZoom={0.2}
      >
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
