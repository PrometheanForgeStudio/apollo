import {
  ask,
  change,
  type Graph,
  type GraphNode,
  inputOf,
  keep,
  type NodeKinds,
  setDefault,
} from "@/lib/studio/workflow"
import { Setting } from "./setting"

export type Commit = (next: (graph: Graph) => Graph) => void

/** Every setting of a node, and what changing one does to the graph. */
export function NodeSettings({
  graph,
  node,
  kinds,
  commit,
  where,
}: {
  graph: Graph
  node: GraphNode
  kinds: NodeKinds
  commit: Commit
  /** Tells the fields of the card from those beside the canvas. */
  where: "card" | "panel"
}) {
  return Object.entries(kinds[node.type]?.params ?? {}).map(([name, param]) => (
    <Setting
      key={`${node.id}-${name}`}
      id={`${where}-${node.id}-${name}`}
      graph={graph}
      kinds={kinds}
      node={node}
      name={name}
      param={param}
      onChange={(value) => {
        const input = inputOf(node.params?.[name])
        if (input !== null) return commit((g) => setDefault(g, input, value))
        const params = { ...node.params, [name]: value }
        if (value === undefined) delete params[name]
        commit((g) => change(g, node.id, { params }))
      }}
      onAsk={(asked) => commit((g) => (asked ? ask : keep)(g, node.id, name))}
      onShare={(input) =>
        commit((g) =>
          change(g, node.id, {
            params: { ...node.params, [name]: { input } },
          })
        )
      }
    />
  ))
}
