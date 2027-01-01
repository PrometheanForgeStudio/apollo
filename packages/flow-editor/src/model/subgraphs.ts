/** Subgraphs: making one of a selection, taking one apart and what one shows. */
import {
  allNodes,
  freshId,
  inputOf,
  portTakes,
  unused,
  type Graph,
  type GraphEdge,
  type GraphNode,
  type NodeKinds,
  type ParamType,
  type Subgraph,
} from "@workspace/flow-editor/model/workflow"
import { outputType } from "@workspace/flow-editor/model/edit"

export const PREFIX = "subgraph."

export const usedBy = (node: GraphNode) =>
  node.type.startsWith(PREFIX) ? node.type.slice(PREFIX.length) : null

/** The graph as a subgraph holds it, to ask it the same things as the whole one. */
const inside = (graph: Graph, subgraph: Subgraph): Graph => ({
  ...graph,
  nodes: subgraph.nodes,
  edges: subgraph.edges,
})

/** The node types, with one for each subgraph of this graph. */
export function withSubgraphs(kinds: NodeKinds, graph: Graph): NodeKinds {
  const all: NodeKinds = { ...kinds }
  const done = new Set<string>()

  function add(name: string) {
    const subgraph = graph.subgraphs?.[name]
    if (!subgraph || done.has(name)) return
    done.add(name)
    // What it uses first, so that their ports are known.
    for (const node of subgraph.nodes) {
      const used = usedBy(node)
      if (used) add(used)
    }
    const view = inside(graph, subgraph)
    const found = (id: string) => {
      const node = subgraph.nodes.find((n) => n.id === id)
      const kind = node && all[node.type]
      return kind ? { node, kind } : null
    }
    const inputs: Record<string, string> = {}
    const optional: string[] = []
    for (const input of subgraph.inputs) {
      const targets = input.to.flatMap((to) => {
        const at = found(to.node)
        if (!at) return []
        const takes = portTakes(view, at.node, at.kind, to.port)
        return takes
          ? [{ takes, optional: at.kind.optional_inputs.includes(to.port) }]
          : []
      })
      if (!targets.length) continue
      inputs[input.name] = targets[0]!.takes
      if (targets.every((x) => x.optional)) optional.push(input.name)
    }
    const outputs: Record<string, string> = {}
    for (const out of subgraph.outputs) {
      const made = outputType(view, all, out.node, out.port)
      if (made) outputs[out.name] = made
    }
    const params: Record<string, ParamType> = {}
    for (const setting of subgraph.settings ?? []) {
      const at = found(setting.node)
      const param = at?.kind.params[setting.param]
      if (!at || !param) continue
      const written = at.node.params?.[setting.param]
      params[setting.name] = {
        ...param,
        required: false,
        default:
          written === undefined || inputOf(written) !== null
            ? param.default
            : written,
      }
    }
    all[PREFIX + name] = {
      title: subgraph.title || name,
      subgraph: name,
      editor: null,
      value: false,
      inputs,
      optional_inputs: optional,
      many: {},
      outputs,
      params,
      approvals: ["none"],
      only: null,
      providers: [],
    }
  }

  for (const name of Object.keys(graph.subgraphs ?? {})) add(name)
  return all
}

/** Every subgraph this one uses, itself included: none of them may be put inside it. */
export function reaches(graph: Graph, name: string, seen = new Set<string>()) {
  if (seen.has(name)) return seen
  seen.add(name)
  for (const node of graph.subgraphs?.[name]?.nodes ?? []) {
    const used = usedBy(node)
    if (used) reaches(graph, used, seen)
  }
  return seen
}

/**
 * The ids the nodes of each use of a subgraph run under, as the pipeline gives them
 * (`workflow/subgraphs.py`): a node's own, or `<the use>.<id>` when that is taken.
 */
export function flatNodes(graph: Graph): Map<string, GraphNode[]> {
  const taken = new Set(graph.nodes.map((n) => n.id))
  const members = new Map<string, GraphNode[]>()
  function use(node: GraphNode, flat: string, within: string[]) {
    const name = usedBy(node)!
    const subgraph = graph.subgraphs?.[name]
    if (!subgraph || within.includes(name)) return []
    const ids = new Map<string, string>()
    for (const n of subgraph.nodes) {
      const id = taken.has(n.id) ? `${flat}.${n.id}` : n.id
      ids.set(n.id, id)
      taken.add(id)
    }
    const found: GraphNode[] = subgraph.nodes.flatMap((n) =>
      usedBy(n)
        ? use(n, ids.get(n.id)!, [...within, name])
        : [{ ...n, id: ids.get(n.id)! }]
    )
    members.set(flat, found)
    return found
  }
  for (const node of graph.nodes) if (usedBy(node)) use(node, node.id, [])
  return members
}

/** `wanted`, or `wanted-2` and so on: the first not in `taken`, which it joins. */
function free(wanted: string, taken: Set<string>) {
  let name = wanted
  for (let n = 2; taken.has(name); n++) name = `${wanted}-${n}`
  taken.add(name)
  return name
}

/** Put these nodes into a subgraph of their own, with one node in their place. */
export function collapse(
  graph: Graph,
  kinds: NodeKinds,
  ids: string[],
  title: string,
  others: string[] = []
): [Graph, string] {
  const chosen = graph.nodes.filter((n) => ids.includes(n.id))
  if (!chosen.length) return [graph, ""]
  const within = new Set(chosen.map((n) => n.id))
  const name = free("subgraph", new Set(Object.keys(graph.subgraphs ?? {})))
  const id = freshId(graph, PREFIX + name, others)
  const made: Subgraph = {
    title,
    nodes: chosen,
    edges: graph.edges.filter(
      (e) => within.has(e.source) && within.has(e.target)
    ),
    inputs: [],
    outputs: [],
  }
  const outer: GraphEdge[] = graph.edges.filter(
    (e) => !within.has(e.source) && !within.has(e.target)
  )
  const inNames = new Set<string>()
  const outNames = new Set<string>()
  const incoming = new Map<string, string>() // outer output -> the input it feeds
  const shown = new Map<string, string>() // inner output -> the output that shows it
  const show = (node: string, port: string) => {
    const key = `${node}:${port}`
    if (!shown.has(key)) {
      const out = free(port, outNames)
      shown.set(key, out)
      made.outputs.push({ name: out, node, port })
    }
    return shown.get(key)!
  }
  for (const edge of graph.edges) {
    const into = within.has(edge.target)
    if (into === within.has(edge.source)) continue
    if (into) {
      const key = `${edge.source}:${edge.sourcePort}`
      let input = incoming.get(key)
      if (input === undefined) {
        input = free(edge.targetPort, inNames)
        incoming.set(key, input)
        made.inputs.push({ name: input, to: [] })
        outer.push({ ...edge, target: id, targetPort: input })
      }
      made.inputs
        .find((i) => i.name === input)!
        .to.push({ node: edge.target, port: edge.targetPort })
    } else
      outer.push({
        ...edge,
        source: id,
        sourcePort: show(edge.source, edge.sourcePort),
      })
  }
  // What nothing is connected to yet is shown too, so that it can be.
  for (const node of chosen) {
    const kind = kinds[node.type]
    if (!kind || kind.editor) continue
    for (const port of Object.keys(kind.inputs))
      if (
        !kind.optional_inputs.includes(port) &&
        !graph.edges.some((e) => e.target === node.id && e.targetPort === port)
      )
        made.inputs.push({
          name: free(port, inNames),
          to: [{ node: node.id, port }],
        })
    if (!graph.edges.some((e) => e.source === node.id))
      for (const port of Object.keys(kind.outputs)) show(node.id, port)
  }
  const [mainNode, mainPort] = graph.main?.split(":") ?? []
  const at = {
    x: Math.min(...chosen.map((n) => n.position?.x ?? 0)),
    y: Math.min(...chosen.map((n) => n.position?.y ?? 0)),
  }
  const main =
    mainNode && within.has(mainNode)
      ? `${id}:${show(mainNode, mainPort!)}`
      : graph.main
  return [
    {
      ...graph,
      nodes: [
        ...graph.nodes.filter((n) => !within.has(n.id)),
        { id, type: PREFIX + name, position: at },
      ],
      edges: outer,
      main,
      subgraphs: { ...graph.subgraphs, [name]: made },
    },
    id,
  ]
}

/** Put a use's nodes back in its place, with the settings it gave them. */
export function unpack(graph: Graph, id: string, others: string[] = []): Graph {
  const node = graph.nodes.find((n) => n.id === id)
  const subgraph = node && graph.subgraphs?.[usedBy(node) ?? ""]
  if (!node || !subgraph) return graph
  // Ids elsewhere in the graph; this subgraph's own are free again when this was its last use.
  const last = !allNodes(graph).some((n) => n !== node && n.type === node.type)
  const freed = new Set(last ? subgraph.nodes.map((n) => n.id) : [])
  const taken = new Set([
    ...others.filter((other) => !freed.has(other)),
    ...graph.nodes.map((n) => n.id),
  ])
  taken.delete(id)
  const ids = new Map(subgraph.nodes.map((n) => [n.id, free(n.id, taken)]))
  const left = Math.min(...subgraph.nodes.map((n) => n.position?.x ?? 0))
  const top = Math.min(...subgraph.nodes.map((n) => n.position?.y ?? 0))
  const nodes = subgraph.nodes.map((inner) => {
    const given = Object.fromEntries(
      (subgraph.settings ?? [])
        .filter((s) => s.node === inner.id && s.name in (node.params ?? {}))
        .map((s) => [s.param, node.params![s.name]])
    )
    return {
      ...inner,
      id: ids.get(inner.id)!,
      ...(Object.keys(given).length
        ? { params: { ...inner.params, ...given } }
        : {}),
      ...(node.mode ? { mode: node.mode } : {}),
      position: {
        x: (inner.position?.x ?? 0) - left + (node.position?.x ?? 0),
        y: (inner.position?.y ?? 0) - top + (node.position?.y ?? 0),
      },
    }
  })
  const edges: GraphEdge[] = subgraph.edges.map((e) => ({
    ...e,
    id: undefined,
    source: ids.get(e.source)!,
    target: ids.get(e.target)!,
  }))
  const out = (port: string) => subgraph.outputs.find((o) => o.name === port)
  for (const edge of graph.edges) {
    const from = edge.source === id ? out(edge.sourcePort) : null
    const source = from ? ids.get(from.node)! : edge.source
    const sourcePort = from ? from.port : edge.sourcePort
    if (edge.target !== id) {
      edges.push({ ...edge, source, sourcePort })
      continue
    }
    for (const to of subgraph.inputs.find((i) => i.name === edge.targetPort)
      ?.to ?? [])
      edges.push({
        source,
        sourcePort,
        target: ids.get(to.node)!,
        targetPort: to.port,
      })
  }
  const [mainNode, mainPort] = graph.main?.split(":") ?? []
  const shown = mainNode === id ? out(mainPort!) : undefined
  return {
    ...graph,
    nodes: [...graph.nodes.filter((n) => n.id !== id), ...nodes],
    edges,
    main: shown ? `${ids.get(shown.node)}:${shown.port}` : graph.main,
  }
}

export type Shown = "input" | "output" | "setting"

export function isShown(
  subgraph: Subgraph,
  what: Shown,
  node: string,
  port: string
) {
  if (what === "input")
    return subgraph.inputs.some((i) =>
      i.to.some((to) => to.node === node && to.port === port)
    )
  if (what === "output")
    return subgraph.outputs.some((o) => o.node === node && o.port === port)
  return !!subgraph.settings?.some((s) => s.node === node && s.param === port)
}

/** Show a port or a setting of a node inside on every node that uses the subgraph, or stop. */
export function setShown(
  graph: Graph,
  name: string,
  what: Shown,
  node: string,
  port: string,
  on: boolean
): Graph {
  const subgraph = graph.subgraphs?.[name]
  if (!subgraph || isShown(subgraph, what, node, port) === on) return graph
  let next = subgraph
  if (what === "input") {
    const taken = new Set(next.inputs.map((i) => i.name))
    next = {
      ...next,
      inputs: on
        ? [...next.inputs, { name: free(port, taken), to: [{ node, port }] }]
        : next.inputs
            .map((i) => ({
              ...i,
              to: i.to.filter((to) => to.node !== node || to.port !== port),
            }))
            .filter((i) => i.to.length),
    }
  } else if (what === "output") {
    const taken = new Set(next.outputs.map((o) => o.name))
    next = {
      ...next,
      outputs: on
        ? [...next.outputs, { name: free(port, taken), node, port }]
        : next.outputs.filter((o) => o.node !== node || o.port !== port),
    }
  } else {
    const settings = next.settings ?? []
    const taken = new Set(settings.map((s) => s.name))
    next = {
      ...next,
      settings: on
        ? [...settings, { name: free(port, taken), node, param: port }]
        : settings.filter((s) => s.node !== node || s.param !== port),
    }
  }
  return { ...graph, subgraphs: { ...graph.subgraphs, [name]: next } }
}

/**
 * After an edit: nothing shows a node that is gone, nothing is connected or set on a port no
 * longer shown, and a subgraph nothing uses is dropped.
 */
export function prune(graph: Graph): Graph {
  if (!graph.subgraphs) return graph
  const trimmed: Record<string, Subgraph> = {}
  for (const [name, subgraph] of Object.entries(graph.subgraphs)) {
    const there = new Set(subgraph.nodes.map((n) => n.id))
    trimmed[name] = {
      ...subgraph,
      inputs: subgraph.inputs
        .map((i) => ({ ...i, to: i.to.filter((to) => there.has(to.node)) }))
        .filter((i) => i.to.length),
      outputs: subgraph.outputs.filter((o) => there.has(o.node)),
      ...(subgraph.settings
        ? { settings: subgraph.settings.filter((s) => there.has(s.node)) }
        : {}),
    }
  }
  function scope<T extends { nodes: GraphNode[]; edges: GraphEdge[] }>(
    of: T
  ): T {
    const shows = (id: string) => {
      const node = of.nodes.find((n) => n.id === id)
      return node ? trimmed[usedBy(node) ?? ""] : undefined
    }
    return {
      ...of,
      nodes: of.nodes.map((node) => {
        const settings = trimmed[usedBy(node) ?? ""]?.settings ?? []
        if (!usedBy(node) || !node.params) return node
        return {
          ...node,
          params: Object.fromEntries(
            Object.entries(node.params).filter(([key]) =>
              settings.some((s) => s.name === key)
            )
          ),
        }
      }),
      edges: of.edges.filter((e) => {
        const from = shows(e.source)
        const to = shows(e.target)
        return (
          (!from || from.outputs.some((o) => o.name === e.sourcePort)) &&
          (!to || to.inputs.some((i) => i.name === e.targetPort))
        )
      }),
    }
  }
  const top = scope(graph)
  const used = new Set<string>()
  function keep(nodes: GraphNode[]) {
    for (const node of nodes) {
      const name = usedBy(node)
      if (!name || used.has(name) || !trimmed[name]) continue
      used.add(name)
      keep(trimmed[name]!.nodes)
    }
  }
  keep(top.nodes)
  const subgraphs = Object.fromEntries(
    Object.entries(trimmed)
      .filter(([name]) => used.has(name))
      .map(([name, subgraph]) => [name, scope(subgraph)])
  )
  return unused({
    ...top,
    subgraphs: used.size ? subgraphs : undefined,
  })
}

export const allIds = (graph: Graph) => allNodes(graph).map((n) => n.id)
