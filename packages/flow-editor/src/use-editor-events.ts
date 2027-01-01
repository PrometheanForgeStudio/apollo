import * as React from "react"

import type { EditorExtensions } from "@workspace/flow-editor/extensions"
import type { RunState } from "@workspace/flow-editor/host"
import { allNodes, type Graph } from "@workspace/flow-editor/model/workflow"

const wires = (graph: Graph) =>
  [
    ...graph.edges,
    ...Object.values(graph.subgraphs ?? {}).flatMap((s) => s.edges),
  ].map(
    (e) =>
      [`${e.source}:${e.sourcePort}>${e.target}:${e.targetPort}`, e] as const
  )

/**
 * Says what changed in the graph and its run, however it came about: an edit, a drop or an
 * undo. Opening a workflow is not a change.
 */
export function useEditorEvents(
  graph: Graph,
  runs: Record<string, RunState>,
  events: EditorExtensions["events"]
) {
  const last = React.useRef(graph)
  React.useEffect(() => {
    const before = last.current
    last.current = graph
    if (!events || before === graph || before.id !== graph.id) return
    const had = new Map(allNodes(before).map((n) => [n.id, n]))
    const has = new Map(allNodes(graph).map((n) => [n.id, n]))
    for (const [id, { type }] of had)
      if (!has.has(id)) events({ type: "removed", node: { id, type } })
    for (const [id, { type }] of has)
      if (!had.has(id)) events({ type: "added", node: { id, type } })
    const wired = new Set(wires(before).map(([key]) => key))
    for (const [key, { source, sourcePort, target, targetPort }] of wires(
      graph
    ))
      if (!wired.has(key))
        events({
          type: "connected",
          source,
          sourcePort,
          target,
          targetPort,
        })
  }, [graph, events])

  // By node and status: a run is polled, so the same one arrives again and again.
  const seen = React.useRef<Record<string, string>>({})
  React.useEffect(() => {
    for (const [node, { status }] of Object.entries(runs))
      if (seen.current[node] !== status) events?.({ type: "run", node, status })
    seen.current = Object.fromEntries(
      Object.entries(runs).map(([node, { status }]) => [node, status])
    )
  }, [runs, events])
}
