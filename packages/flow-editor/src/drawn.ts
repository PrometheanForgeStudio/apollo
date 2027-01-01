import type { EditorNode } from "@workspace/flow-editor/node"
import { inputPorts, type Graph, type NodeKinds } from "@workspace/flow-editor/model/workflow"
import { GROUP, type GroupNode } from "@workspace/flow-editor/group-node"

export type CanvasNode = EditorNode | GroupNode

/** The nodes React Flow draws, keeping what it knows about them: their size and selection.
 * Groups come first, so that they are behind. */
export function drawn(
  graph: Graph,
  kinds: NodeKinds,
  before: CanvasNode[],
  select?: string
): CanvasNode[] {
  const was = (id: string) => before.find((n) => n.id === id)
  const groups = (graph.groups ?? []).map((group): GroupNode => {
    const id = GROUP + group.id
    return {
      ...(was(id) as GroupNode | undefined),
      id,
      type: "frame",
      position: { x: group.x, y: group.y },
      width: group.width,
      height: group.height,
      zIndex: -1,
      data: { group },
    }
  })
  const nodes = graph.nodes.map((node): EditorNode => {
    const old = was(node.id) as EditorNode | undefined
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
          ? inputPorts(graph, node, kinds[node.type]!, kinds)
          : {},
      },
    }
  })
  return [...groups, ...nodes]
}
