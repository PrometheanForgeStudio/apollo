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
import { AgentModel } from "./agent-model"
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
  const picksModel = node.type === "agent.run"
  return Object.entries(kinds[node.type]?.params ?? {}).map(([name, param]) =>
    picksModel && name === "model" ? null : picksModel && name === "agent" ? (
      <AgentModel
        key={`${node.id}-${name}`}
        id={`${where}-${node.id}-model`}
        node={node}
        onChange={(agent, model) => {
          const params: Record<string, unknown> = {
            ...node.params,
            agent,
            model,
          }
          if (!agent) delete params.agent
          if (!model) delete params.model
          commit((g) => change(g, node.id, { params }))
        }}
      />
    ) : (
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
    )
  )
}
