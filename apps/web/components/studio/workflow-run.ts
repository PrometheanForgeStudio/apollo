import * as React from "react"

import { useStudio } from "@/lib/studio/api"
import type {
  Artifact,
  AssetDetail,
  StageState,
  VersionRecord,
} from "@/lib/studio/types"
import type { Graph, GraphNode } from "@/lib/studio/workflow"

/** Exporting is one node and three stages. */
const EXPORT = ["engine-import", "engine-check", "package"]
// What the node shows is the stage that matters most now.
const FIRST = [
  "failed",
  "rejected",
  "cancelled",
  "awaiting-approval",
  "running",
  "pending",
  "completed",
  "skipped",
]
/** Gates with something to read before deciding, which the asset's page shows. */
const READ_FIRST = /^(request|change|build(-\d+)?)$/

export type NodeRun = {
  status: StageState["status"] | "interrupted"
  state?: StageState
  made: Artifact[]
  /** The stage that waits for a person, if one does. */
  gate?: { stage: string; readFirst: boolean }
}

const stagesOf = (node: GraphNode) =>
  node.type === "engine.export" ? EXPORT : [node.id]

/** What a gate is decided on: what the stage drew, or what it is about to be made from. */
function shownBy(rec: VersionRecord, stages: string[]): Artifact[] {
  const before = rec.plan.filter(
    (row) => stages.includes(row.id) && row.approval === "before"
  )
  const refs = before.flatMap((row) => Object.values(row.inputs ?? {}))
  const made = Object.values(rec.artifacts).filter((a) =>
    stages.includes(a.stage)
  )
  return made.length ? made : refs.flatMap((ref) => rec.artifacts[ref] ?? [])
}

function nodeRuns(graph: Graph, rec: VersionRecord) {
  const runs: Record<string, NodeRun> = {}
  for (const node of graph.nodes) {
    // A node added or replaced since the run has nothing to show.
    const then = rec.workflow?.nodes.find((n) => n.id === node.id)
    if (then?.type !== node.type) continue
    const stages = stagesOf(node)
    const states = stages.flatMap((id) => rec.stages[id] ?? [])
    const state = states.sort(
      (a, b) => FIRST.indexOf(a.status) - FIRST.indexOf(b.status)
    )[0]
    const waits = rec.approvals.find(
      (a) => stages.includes(a.stage_id) && a.state === "pending"
    )
    const status = waits ? "awaiting-approval" : (state?.status ?? "pending")
    runs[node.id] = {
      status: rec.interrupted && status === "running" ? "interrupted" : status,
      state,
      made: shownBy(rec, stages),
      gate: waits && {
        stage: waits.stage_id,
        readFirst: READ_FIRST.test(waits.stage_id),
      },
    }
  }
  return runs
}

/** The latest version this workflow made of an asset, node by node. */
export function useWorkflowRun(
  graph: Graph,
  asset: string,
  /** Versions of this workflow there were before the run just started: not its result. */
  since: number
) {
  const { data: detail, reload } = useStudio<AssetDetail>(
    asset ? `/assets/${asset}` : null,
    3000
  )
  const mine =
    detail?.id === asset
      ? detail.versions_detail.filter(
          (v) => v.pipeline === `workflow-${graph.id}`
        )
      : []
  const version = mine.length > since ? mine.at(-1)!.version : ""
  const { data: rec, reload: reloadVersion } = useStudio<VersionRecord>(
    version ? `/assets/${asset}/versions/${version}` : null,
    2000
  )
  const current =
    rec && rec.asset_id === asset && rec.version === version ? rec : undefined
  const nodes = React.useMemo(
    () => (current ? nodeRuns(graph, current) : {}),
    [graph, current]
  )
  const refresh = React.useCallback(() => {
    reload()
    reloadVersion()
  }, [reload, reloadVersion])
  return { nodes, version, loaded: detail?.id === asset, refresh }
}
