/** `apollo.workflow/1`, as the editor holds it, and the changes it makes to one. */

export type GraphNode = {
  id: string
  type: string
  title?: string
  provider?: string
  params?: Record<string, unknown>
  position?: { x: number; y: number }
  approval?: "none" | "before" | "after"
  /** A muted node does not run; a bypassed one hands on what it was given. */
  mode?: "mute" | "bypass"
  /** The input that takes a list: the node runs once for each item of it. */
  each?: string
  /** Inputs that take one item of a list, by its number from 1. */
  take?: Record<string, number>
}

/** A box drawn around nodes. */
export type Group = {
  id?: string
  title?: string
  x: number
  y: number
  width: number
  height: number
}

export type GraphEdge = {
  id?: string
  source: string
  sourcePort: string
  target: string
  targetPort: string
  portType?: string
}

export type Graph = {
  schema: string
  id: string
  version?: number
  label?: string
  inputs?: Record<string, { title?: string; default?: unknown }>
  nodes: GraphNode[]
  edges: GraphEdge[]
  main?: string | null
  groups?: Group[]
  subgraphs?: Record<string, Subgraph>
}

export type Port = { node: string; port: string }

/** Nodes used as one node, and what of them that node shows. */
export type Subgraph = {
  title?: string
  nodes: GraphNode[]
  edges: GraphEdge[]
  inputs: { name: string; to: Port[] }[]
  outputs: ({ name: string } & Port)[]
  settings?: { name: string; node: string; param: string }[]
  groups?: Group[]
}

export type ParamType = {
  kind: "text" | "number" | "bool" | "list"
  choices: string[]
  default: unknown
  required: boolean
  /** May run to several lines. */
  lines: boolean
  /** The port type a connection needs to fill it; null where it cannot. */
  takes: string | null
}

export type NodeKind = {
  title: string
  /** It arranges the graph and nothing of it runs. */
  editor: "reroute" | "note" | null
  /** Its inputs can take a list. */
  lists?: boolean
  /** It works out a value for settings, and is not run as a step. */
  value: boolean
  /** It is a use of this subgraph. */
  subgraph?: string
  inputs: Record<string, string>
  optional_inputs: string[]
  /** Ports there can be any number of, by the start of their name. */
  many: Record<string, { type: string; numbered: boolean }>
  outputs: Record<string, string>
  params: Record<string, ParamType>
  approvals: ("none" | "before" | "after")[]
  /** A workflow has one node of each kind named here: export, check, and each with a fixed name. */
  only: string | null
  /** What can do the node's work, its usual one first. Empty when Apollo does it. */
  providers: string[]
}

export type NodeKinds = Record<string, NodeKind>

/** Every node of the graph and of its subgraphs. */
export function allNodes(graph: Graph): GraphNode[] {
  return [
    ...graph.nodes,
    ...Object.values(graph.subgraphs ?? {}).flatMap((s) => s.nodes),
  ]
}

/** The graph as seen inside one of its subgraphs; with no name, the graph itself. */
export function view(graph: Graph, name: string): Graph {
  const inside = graph.subgraphs?.[name]
  if (!inside) return graph
  const { nodes, edges, groups } = inside
  return { ...graph, nodes, edges, groups, main: undefined }
}

/** The graph with what was changed in that view put back. */
export function writeBack(graph: Graph, name: string, next: Graph): Graph {
  if (!name || !graph.subgraphs?.[name]) return next
  const subgraphs = next.subgraphs ?? graph.subgraphs
  return {
    ...graph,
    inputs: (graph.inputs || next.inputs) && {
      ...graph.inputs,
      ...next.inputs,
    },
    subgraphs: {
      ...subgraphs,
      [name]: {
        ...subgraphs[name]!,
        nodes: next.nodes,
        edges: next.edges,
        groups: next.groups,
      },
    },
  }
}

export const SCHEMA = "apollo.workflow/1"
export const WORKFLOW_ID = /^[a-z0-9][a-z0-9-]{0,54}$/

/** The input a parameter takes its value from, if it does. */
export function inputOf(value: unknown): string | null {
  return value && typeof value === "object" && "input" in value
    ? String(value.input)
    : null
}

// What a run already takes under these names.
const TAKEN = ["engine", "name", "seed", "change_version"]

/** Ask for a setting at every run. What it was set to stays as what a run gets when none is given. */
export function ask(graph: Graph, id: string, name: string): Graph {
  const node = graph.nodes.find((n) => n.id === id)!
  const value = node.params?.[name]
  const taken = new Set([...TAKEN, ...Object.keys(graph.inputs ?? {})])
  let input = name
  if (taken.has(input)) input = `${id}-${name}`.replaceAll(".", "-")
  for (let n = 2; taken.has(input); n++) input = `${id}-${name}-${n}`
  input = input.replaceAll(".", "-").slice(0, 64)
  const spec = value === undefined ? {} : { default: value }
  return change(
    {
      ...graph,
      inputs: { ...graph.inputs, [input]: { title: name, ...spec } },
    },
    id,
    { params: { ...node.params, [name]: { input } } }
  )
}

/** Write a setting into the node again, with what its input gave when nothing else was. */
export function keep(graph: Graph, id: string, name: string): Graph {
  const node = graph.nodes.find((n) => n.id === id)!
  const input = inputOf(node.params?.[name])
  if (input === null) return graph
  const value = graph.inputs?.[input]?.default
  const params = { ...node.params, [name]: value }
  if (value === undefined) delete params[name]
  return unused(change(graph, id, { params }))
}

/** What an input gives when a run says nothing; without it, every run has to. */
export function setDefault(graph: Graph, input: string, value: unknown): Graph {
  const spec = { ...graph.inputs?.[input], default: value }
  if (value === undefined) delete spec.default
  return { ...graph, inputs: { ...graph.inputs, [input]: spec } }
}

/** An asset's workflow without what is only that asset's: its files, versions, description and
 * seeds. Files and versions are asked for at every run. */
export function standard(graph: Graph): Graph {
  return Object.keys(graph.subgraphs ?? {}).reduce(
    (next, name) => writeBack(next, name, cleared(view(next, name))),
    cleared(graph)
  )
}

function cleared(graph: Graph): Graph {
  const own = ["path", "version", "prompt", "model_id"]
  let next = graph
  for (const node of graph.nodes) {
    for (const name of ["path", "version"])
      if (typeof node.params?.[name] === "string")
        next = ask(next, node.id, name)
    if (typeof node.params?.seed === "number")
      next = {
        ...next,
        nodes: next.nodes.map((n) => {
          if (n.id !== node.id) return n
          const { seed, ...params } = n.params!
          void seed
          return { ...n, params }
        }),
      }
  }
  for (const node of next.nodes)
    for (const [name, value] of Object.entries(node.params ?? {})) {
      const input = inputOf(value)
      if (input !== null && own.includes(name))
        next = setDefault(next, input, undefined)
    }
  return next
}

/** Without the inputs no setting takes. */
export function unused(graph: Graph): Graph {
  const used = new Set(
    allNodes(graph).flatMap((n) => Object.values(n.params ?? {}).map(inputOf))
  )
  return {
    ...graph,
    inputs:
      graph.inputs &&
      Object.fromEntries(
        Object.entries(graph.inputs).filter(([name]) => used.has(name))
      ),
  }
}

/**
 * A node's input ports and what each takes ("a|b": either). Of the numbered ones, those connected
 * and one more; the others are named after the node's `parts`. A setting is a port too when it
 * is connected, or when the graph has a node that works out values.
 */
export function inputPorts(
  graph: Graph,
  node: GraphNode,
  kind: NodeKind,
  kinds?: NodeKinds
): Record<string, string> {
  const ports = { ...kind.inputs }
  const wired = graph.edges
    .filter((e) => e.target === node.id)
    .map((e) => e.targetPort)
  for (const [prefix, many] of Object.entries(kind.many)) {
    const names = new Set(wired.filter((port) => port.startsWith(prefix)))
    if (many.numbered) {
      let next = 1
      while (names.has(`${prefix}${next}`)) next++
      names.add(`${prefix}${next}`)
    } else {
      const parts: unknown = node.params?.parts
      for (const part of Array.isArray(parts) ? parts : [])
        if (part?.name) names.add(`${prefix}${part.name}`)
    }
    for (const name of [...names].sort((a, b) =>
      a.localeCompare(b, undefined, { numeric: true })
    ))
      ports[name] = many.type
  }
  const values = graph.nodes.some((n) => kinds?.[n.type]?.value)
  for (const [name, { takes }] of Object.entries(kind.params))
    if (takes && !(name in ports) && (values || wired.includes(name)))
      ports[name] = takes
  return ports
}

/** What a port of a node takes, shown or not. */
export function portTakes(
  graph: Graph,
  node: GraphNode,
  kind: NodeKind,
  port: string
): string | undefined {
  return (
    inputPorts(graph, node, kind)[port] ?? kind.params[port]?.takes ?? undefined
  )
}

/** An id for a new node: its type's last word, numbered if taken. */
export function freshId(graph: Graph, type: string, others: string[] = []) {
  const base = type === "engine.export" ? "package" : type.split(".")[1]!
  const taken = new Set([...others, ...allNodes(graph).map((n) => n.id)])
  let id = base
  for (let n = 2; taken.has(id); n++) id = `${base}-${n}`
  return id
}

export function addNode(
  graph: Graph,
  type: string,
  /** Ids used where this view does not see. */
  others: string[] = []
): [Graph, string] {
  const id = freshId(graph, type, others)
  // To the right of what is there, where it covers nothing.
  const x = graph.nodes.length
    ? Math.max(...graph.nodes.map((n) => n.position?.x ?? 0)) + 330
    : 0
  const node = { id, type, position: { x, y: 0 } }
  return [{ ...graph, nodes: [...graph.nodes, node] }, id]
}

/** A second node like this one, a little below it, with no connections. */
export function duplicate(
  graph: Graph,
  id: string,
  others: string[] = []
): Graph {
  const node = graph.nodes.find((n) => n.id === id)
  if (!node) return graph
  const { x, y } = node.position ?? { x: 0, y: 0 }
  const copy = {
    ...structuredClone(node),
    id: freshId(graph, node.type, others),
    position: { x: x + 40, y: y + 40 },
  }
  return { ...graph, nodes: [...graph.nodes, copy] }
}

/** Without these nodes and connections, and without the inputs nothing takes any more. */
export function remove(
  graph: Graph,
  nodeIds: string[],
  edges: { target: string; targetPort: string }[]
): Graph {
  const nodes = graph.nodes.filter((n) => !nodeIds.includes(n.id))
  return unused({
    ...graph,
    nodes,
    edges: graph.edges.filter(
      (e) =>
        !nodeIds.includes(e.source) &&
        !nodeIds.includes(e.target) &&
        !edges.some(
          (x) => x.target === e.target && x.targetPort === e.targetPort
        )
    ),
    main: nodeIds.includes(graph.main?.split(":")[0] ?? "")
      ? undefined
      : graph.main,
  })
}

/** Connect two ports. An input takes one connection, so a new one replaces it. */
export function connect(graph: Graph, edge: GraphEdge): Graph {
  return {
    ...graph,
    edges: [
      ...graph.edges.filter(
        (e) => e.target !== edge.target || e.targetPort !== edge.targetPort
      ),
      edge,
    ],
  }
}

/** Whether `from` already takes something from `to`, directly or not. */
export function feeds(graph: Graph, to: string, from: string): boolean {
  const seen = new Set<string>()
  const look = [from]
  while (look.length) {
    const id = look.pop()!
    if (id === to) return true
    if (seen.has(id)) continue
    seen.add(id)
    for (const e of graph.edges) if (e.target === id) look.push(e.source)
  }
  return false
}

export function change(
  graph: Graph,
  id: string,
  patch: Partial<GraphNode>
): Graph {
  return {
    ...graph,
    nodes: graph.nodes.map((n) => (n.id === id ? { ...n, ...patch } : n)),
  }
}

const COLUMNS = 3
// A card's height before the canvas has measured it, and the room between two.
const ROW = 280
const GAP = 40

/**
 * A template as it opens: one with frames is already laid out, any other comes in one row, too long
 * to read.
 */
export function layoutTemplate(graph: Graph): Graph {
  return graph.groups?.length ? graph : arrange(graph)
}

/**
 * A column per step of the longest chain that leads to a node, wrapped into a grid: a long chain in
 * one row is too small to read once it is fitted to the screen.
 */
export function arrange(
  graph: Graph,
  /** How tall each card is on the canvas. */
  heights: Map<string, number> = new Map()
): Graph {
  const depth = new Map<string, number>()
  const depthOf = (id: string, seen: Set<string>): number => {
    if (depth.has(id)) return depth.get(id)!
    if (seen.has(id)) return 0 // a circle: the check will say so
    seen.add(id)
    const d = Math.max(
      0,
      ...graph.edges
        .filter((e) => e.target === id)
        .map((e) => depthOf(e.source, seen) + 1)
    )
    depth.set(id, d)
    return d
  }
  // How far down each column is filled.
  const filled = new Map<number, number>()
  const places = graph.nodes.map((node) => {
    const step = depthOf(node.id, new Set())
    const y = filled.get(step) ?? 0
    filled.set(step, y + (heights.get(node.id) ?? ROW - GAP) + GAP)
    return { step, y }
  })
  // Each band of columns starts under the tallest column of the bands above it.
  const tops: number[] = [0]
  const bands = Math.ceil((Math.max(-1, ...filled.keys()) + 1) / COLUMNS)
  for (let band = 1; band < bands; band++) {
    const tallest = Math.max(
      ROW,
      ...[...filled]
        .filter(([step]) => Math.floor(step / COLUMNS) === band - 1)
        .map(([, height]) => height)
    )
    tops[band] = tops[band - 1]! + tallest + 60
  }
  return {
    ...graph,
    nodes: graph.nodes.map((node, i) => {
      const { step, y } = places[i]!
      const x = (step % COLUMNS) * 330
      const top = tops[Math.floor(step / COLUMNS)]!
      return { ...node, position: { x, y: top + y } }
    }),
  }
}
