/** Muting, bypassing, grouping and the types that pass through a reroute. */
import {
  connect,
  inputOf,
  portTakes,
  type Graph,
  type GraphNode,
  type Group,
  type NodeKinds,
} from "@workspace/flow-editor/model/workflow"

/** A port that takes or gives anything: a reroute's. */
export const ANY = "*"

/** The type that comes out of a port, followed back through reroutes; `ANY` when nothing says. */
export function outputType(
  graph: Graph,
  kinds: NodeKinds,
  id: string,
  port: string,
  seen = new Set<string>()
): string | undefined {
  const node = graph.nodes.find((n) => n.id === id)
  const made = node && kinds[node.type]?.outputs[port]
  if (made && node.each) return "list" // run for each item, it gives lists
  if (made !== ANY || seen.has(id)) return made
  seen.add(id)
  const into = graph.edges.find((e) => e.target === id)
  return into
    ? outputType(graph, kinds, into.source, into.sourcePort, seen)
    : ANY
}

/** What an input port takes; a reroute takes what what it feeds takes. */
export function inputType(
  graph: Graph,
  kinds: NodeKinds,
  id: string,
  port: string,
  seen = new Set<string>()
): string | undefined {
  const node = graph.nodes.find((n) => n.id === id)
  const kind = node && kinds[node.type]
  const takes = kind && portTakes(graph, node, kind, port)
  if (takes !== ANY || seen.has(id)) return takes
  seen.add(id)
  const onwards = graph.edges
    .filter((e) => e.source === id)
    .map((e) => inputType(graph, kinds, e.target, e.targetPort, seen))
  return onwards.find((type) => type !== ANY) ?? ANY
}

export function fits(made: string, takes: string) {
  return made === ANY || takes === ANY || takes.split("|").includes(made)
}

export type Mode = GraphNode["mode"]

export function setMode(graph: Graph, ids: string[], mode: Mode): Graph {
  return {
    ...graph,
    nodes: graph.nodes.map((n) => {
      if (!ids.includes(n.id)) return n
      const { mode: before, ...rest } = n
      void before
      return mode ? { ...rest, mode } : rest
    }),
  }
}

/** Set the mode on all of them, or take it off when they all have it: one key does both. */
export function toggleMode(
  graph: Graph,
  kinds: NodeKinds,
  ids: string[],
  mode: NonNullable<Mode>
): Graph {
  const able = graph.nodes.filter(
    (n) => ids.includes(n.id) && !kinds[n.type]?.editor
  )
  const all = able.every((n) => n.mode === mode)
  return setMode(
    graph,
    able.map((n) => n.id),
    all ? undefined : mode
  )
}

export type Box = { x: number; y: number; width: number; height: number }

const MARGIN = 24
const HEADING = 40

export function addGroup(graph: Graph, around: Box, title: string): Graph {
  const taken = new Set((graph.groups ?? []).map((g) => g.id))
  let n = 1
  while (taken.has(`group-${n}`)) n++
  const group: Group = {
    id: `group-${n}`,
    title,
    x: Math.round(around.x - MARGIN),
    y: Math.round(around.y - MARGIN - HEADING),
    width: Math.round(around.width + MARGIN * 2),
    height: Math.round(around.height + MARGIN * 2 + HEADING),
  }
  return { ...graph, groups: [...(graph.groups ?? []), group] }
}

export function changeGroup(
  graph: Graph,
  id: string,
  patch: Partial<Group>
): Graph {
  return {
    ...graph,
    groups: graph.groups?.map((g) => (g.id === id ? { ...g, ...patch } : g)),
  }
}

export function removeGroups(graph: Graph, ids: string[]): Graph {
  if (!ids.length) return graph
  const groups = graph.groups?.filter((g) => !ids.includes(g.id!))
  return { ...graph, groups: groups?.length ? groups : undefined }
}

/** Move a group, and with it the nodes that start inside it. */
export function moveGroup(
  graph: Graph,
  id: string,
  to: { x: number; y: number }
): Graph {
  const group = graph.groups?.find((g) => g.id === id)
  if (!group) return graph
  const dx = Math.round(to.x) - group.x
  const dy = Math.round(to.y) - group.y
  if (!dx && !dy) return graph
  const inside = ({ x, y }: { x: number; y: number }) =>
    x >= group.x &&
    y >= group.y &&
    x < group.x + group.width &&
    y < group.y + group.height
  return {
    ...changeGroup(graph, id, { x: group.x + dx, y: group.y + dy }),
    nodes: graph.nodes.map((n) =>
      n.position && inside(n.position)
        ? { ...n, position: { x: n.position.x + dx, y: n.position.y + dy } }
        : n
    ),
  }
}

/** The inputs a setting of this kind could share, each with the kind its first taker has. */
export function sharable(
  graph: Graph,
  kinds: NodeKinds,
  kind: string
): string[] {
  const found = new Set<string>()
  for (const node of graph.nodes)
    for (const [name, value] of Object.entries(node.params ?? {})) {
      const input = inputOf(value)
      if (input !== null && kinds[node.type]?.params[name]?.kind === kind)
        found.add(input)
    }
  return [...found].sort()
}

/** The port of a new node of this kind that a wire let go on the canvas would join. */
export function portFor(
  kind: NodeKinds[string],
  /** The end the wire was dragged from. */
  from: "source" | "target",
  type: string
): string | undefined {
  if (from === "target")
    return Object.keys(kind.outputs).find((port) =>
      fits(kind.outputs[port]!, type)
    )
  const inputs: [string, string][] = [
    ...Object.entries(kind.inputs),
    ...Object.entries(kind.many)
      .filter(([, many]) => many.numbered)
      .map(([prefix, many]): [string, string] => [`${prefix}1`, many.type]),
    ...Object.entries(kind.params).flatMap(
      ([name, { takes }]): [string, string][] => (takes ? [[name, takes]] : [])
    ),
  ]
  return inputs.find(([, takes]) => fits(type, takes))?.[0]
}

/** Whether a list can go into this input, run over or one item taken. */
export function takesItems(
  graph: Graph,
  kinds: NodeKinds,
  id: string,
  port: string
): boolean {
  const node = graph.nodes.find((n) => n.id === id)
  if (!node || !kinds[node.type]?.lists) return false
  const takes = inputType(graph, kinds, id, port)
  return !!takes && takes !== ANY && !takes.split("|").includes("list")
}

/** Forget how a node used a list on an input nothing is connected to. */
export function tidyLists(graph: Graph): Graph {
  const wired = new Set(graph.edges.map((e) => `${e.target}:${e.targetPort}`))
  return {
    ...graph,
    nodes: graph.nodes.map((node) => {
      const { each, take, ...rest } = node
      if (!each && !take) return node
      const kept = Object.entries(take ?? {}).filter(([port]) =>
        wired.has(`${node.id}:${port}`)
      )
      return {
        ...rest,
        ...(each && wired.has(`${node.id}:${each}`) ? { each } : {}),
        ...(kept.length ? { take: Object.fromEntries(kept) } : {}),
      }
    }),
  }
}

/** Use the list on an input one item at a time (`all`), or take item `item` of it. */
export function useItem(
  graph: Graph,
  id: string,
  port: string,
  item: number | "all"
): Graph {
  return {
    ...graph,
    nodes: graph.nodes.map((node) => {
      if (node.id !== id) return node
      const { each, take, ...rest } = node
      const others = { ...take }
      delete others[port]
      // One input is run over; any other that takes a list takes an item.
      const next = item === "all" ? port : each === port ? undefined : each
      if (item === "all" && each && each !== port) others[each] = 1
      else if (item !== "all") others[port] = item
      return {
        ...rest,
        ...(next ? { each: next } : {}),
        ...(Object.keys(others).length ? { take: others } : {}),
      }
    }),
  }
}

/** Connect, and when a list goes into an input for one thing, say how the node uses it. */
export function join(
  graph: Graph,
  kinds: NodeKinds,
  edge: Graph["edges"][number]
): Graph {
  const before = tidyLists({
    ...graph,
    edges: graph.edges.filter(
      (e) => e.target !== edge.target || e.targetPort !== edge.targetPort
    ),
  })
  const made = outputType(before, kinds, edge.source, edge.sourcePort)
  const next = connect(before, edge)
  if (
    made !== "list" ||
    !takesItems(before, kinds, edge.target, edge.targetPort)
  )
    return next
  const node = before.nodes.find((n) => n.id === edge.target)!
  return useItem(next, edge.target, edge.targetPort, node.each ? 1 : "all")
}
