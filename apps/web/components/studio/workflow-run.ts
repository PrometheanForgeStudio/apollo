import * as React from "react"

import { useStudio } from "@workspace/studio-web/api"
import type {
  Artifact,
  AssetDetail,
  StageState,
  VersionRecord,
} from "@/lib/studio/types"
import type { Graph, GraphNode } from "@workspace/flow-editor/model/workflow"
import { flatNodes } from "@workspace/flow-editor/model/subgraphs"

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

/** Custom, loading and sampling nodes run in a worker. */
const inWorker = (node: GraphNode) =>
  node.type.startsWith("custom.") || node.type.startsWith("diffusion.")

function stagesOf(node: GraphNode, rec: VersionRecord) {
  if (node.type === "engine.export") return EXPORT
  if (!inWorker(node)) return [node.id]
  // Worker nodes that share values in memory run as one stage.
  return rec.plan
    .filter((row) =>
      (row.params?.graph as { id: string }[] | undefined)?.some(
        (n) => n.id === node.id
      )
    )
    .map((row) => row.id)
}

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

/** The name an earlier Apollo gave the project workflow it made of a version. */
const versionWorkflowId = (asset: string, version: string) =>
  `${asset.slice(0, 47)}-${version}`

function nodeRuns(graph: Graph, rec: VersionRecord) {
  const runs: Record<string, NodeRun> = {}
  const members = flatNodes(graph)
  for (const node of graph.nodes) {
    // A node added or replaced since the run has nothing to show. A built-in pipeline's version
    // keeps no graph: there, a node is the stage of its name.
    const kept = rec.workflow ?? rec.graph
    if (kept && kept.nodes.find((n) => n.id === node.id)?.type !== node.type)
      continue
    // A use of a subgraph shows what all its nodes did.
    const inside = members.get(node.id) ?? [node]
    const stages = inside.flatMap((n) => stagesOf(n, rec))
    if (!stages.some((id) => rec.plan.some((row) => row.id === id))) continue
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
      // A worker's stage holds the files of all its nodes, each named after the one that made it.
      made: shownBy(rec, stages).filter(
        (a) =>
          !inside.every(inWorker) ||
          inside.some((n) => a.name.startsWith(`${n.id}.`))
      ),
      gate: waits && {
        stage: waits.stage_id,
        readFirst: READ_FIRST.test(waits.stage_id),
      },
    }
  }
  return runs
}

/** The latest version this workflow made of an asset, node by node. A workflow taken from a
 * version shows that version until it has made one of its own. */
export function useWorkflowRun(
  graph: Graph,
  asset: string,
  /** Versions of this workflow there were before the run just started: not its result. */
  since: number,
  /** The asset's own workflow, before a run of it is started here: the version to show, `""` for
   * the latest. */
  standing?: string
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
  const source = mine.length
    ? undefined
    : detail?.versions_detail.find(
        (v) => graph.id === versionWorkflowId(asset, v.version)
      )
  const version =
    detail?.id === asset && standing !== undefined
      ? standing || (detail.versions_detail.at(-1)?.version ?? "")
      : mine.length > since
        ? mine.at(-1)!.version
        : detail?.id === asset
          ? (source?.version ?? "")
          : ""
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
