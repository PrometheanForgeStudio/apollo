import type { EditorNode } from "@/components/studio/workflow-node"
import { inputPorts, type Graph, type NodeKinds } from "@/lib/studio/workflow"

/** The nodes React Flow draws, keeping what it knows about them: their size and selection. */
export function drawn(
  graph: Graph,
  kinds: NodeKinds,
  before: EditorNode[],
  select?: string
): EditorNode[] {
  return graph.nodes.map((node) => {
    const old = before.find((n) => n.id === node.id)
    return {
      ...old,
      id: node.id,
      type: "node",
      position: node.position ?? { x: 0, y: 0 },
      selected: select ? node.id === select : old?.selected,
      data: {
        node,
        kind: kinds[node.type],
        inputs: kinds[node.type]
          ? inputPorts(graph, node, kinds[node.type]!)
          : {},
      },
    }
  })
}
