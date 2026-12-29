import {
  inputOf,
  setDefault,
  type Graph,
  type NodeKinds,
} from "@/lib/studio/workflow"

/** The first setting that takes this input, which says what kind of thing it is. */
export function takenBy(graph: Graph, input: string) {
  for (const node of graph.nodes)
    for (const [param, value] of Object.entries(node.params ?? {}))
      if (inputOf(value) === input) return { node, param }
}

/** The graph with what was typed as what its inputs give, so the editor runs it again as it is. */
export function filled(
  graph: Graph,
  kinds: NodeKinds,
  values: Record<string, string>
): Graph {
  let next = graph
  for (const [input, text] of Object.entries(values)) {
    const taken = takenBy(graph, input)
    if (!taken || !text) continue
    const kind = kinds[taken.node.type]?.params[taken.param]?.kind
    const value =
      kind === "number"
        ? Number(text)
        : kind === "bool"
          ? text === "true"
          : text
    // A licence declared for the file that was there says nothing about another one.
    if (taken.param === "path" && value !== graph.inputs?.[input]?.default)
      for (const [name, unsaid] of [
        ["licence", "unknown"],
        ["licence_note", ""],
      ] as const) {
        const written = taken.node.params?.[name]
        const source = inputOf(written)
        if (source !== null) next = setDefault(next, source, unsaid)
        else if (written !== undefined)
          next = {
            ...next,
            nodes: next.nodes.map((n) =>
              n.id === taken.node.id
                ? { ...n, params: { ...n.params, [name]: unsaid } }
                : n
            ),
          }
      }
    next = setDefault(next, input, value)
  }
  return next
}
