"use client"

import { useTranslation } from "react-i18next"
import { Background, Controls, ReactFlow } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import type {
  Approval,
  Artifact,
  PlanRow,
  StageState,
} from "@/lib/studio/types"
import { heard, layout, onCard } from "@/components/studio/pipeline/layout"
import { StageCard } from "@/components/studio/pipeline/stage-card"
import type {
  Actions,
  Gates,
  StageNode,
} from "@/components/studio/pipeline/types"

const NODE_TYPES = { stage: StageCard }

/** The same plan as `StageTimeline`, drawn as a graph. Nothing is edited here; a waiting gate is decided on its node. */
export function PipelineCanvas({
  plan,
  stages,
  approvals = [],
  artifacts = {},
  gates,
  actions,
}: {
  plan: PlanRow[]
  stages?: Record<string, StageState>
  approvals?: Approval[]
  /** What the version has made so far, which says what each connection carries. */
  artifacts?: Record<string, Artifact>
  /** Given, a waiting stage is decided on its node. */
  gates?: Gates
  /** Given for a workflow's version: run or forget a stage from its node. */
  actions?: Actions
}) {
  const { t } = useTranslation("studio")
  const { places, edges } = layout(plan, artifacts, stages, approvals)
  const nodes: StageNode[] = places.map(
    ({ row, position, inputs, outputs }) => {
      const gate = approvals.find((a) => a.stage_id === row.id)
      const drawn = onCard(
        row,
        artifacts,
        stages?.[row.id],
        gate?.state === "pending"
      )
      return {
        id: row.id,
        type: "stage",
        position,
        data: {
          row,
          inputs,
          outputs,
          state: stages?.[row.id],
          gate,
          // The request gate is not a node of the graph.
          actions: row.id === "request" ? undefined : actions,
          waiting: gate?.state === "pending" ? gates : undefined,
          sounds:
            gates &&
            heard(row, artifacts).map((a) => ({
              path: a.path,
              url: gates.src(a.path),
            })),
          shown:
            gates && drawn.length ? { ...gates, pictures: drawn } : undefined,
        },
      }
    }
  )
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
