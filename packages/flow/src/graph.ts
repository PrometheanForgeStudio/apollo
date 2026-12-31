/** Pure operations on any graph of things with ids, joined by links from one to another. */

export type Point = { x: number; y: number }
export type FlowItem = { id: string; position?: Point }
export type FlowLink = { source: string; target: string }

/** Whether the links lead from `from` to `to`; a node always reaches itself. */
export function reaches(
  links: readonly FlowLink[],
  from: string,
  to: string
): boolean {
  const seen = new Set<string>()
  const next = [from]
  while (next.length) {
    const id = next.pop()!
    if (id === to) return true
    if (seen.has(id)) continue
    seen.add(id)
    for (const link of links) if (link.source === id) next.push(link.target)
  }
  return false
}

const COLUMNS = 3
const COLUMN = 330
const ROW = 280
const GAP = 40
const BAND = 60

/** A column for each step along the links, wrapping into bands so that a long chain stays readable. */
export function arrange<N extends FlowItem>(
  nodes: readonly N[],
  links: readonly FlowLink[],
  /** How tall each card is on the canvas. */
  heights: ReadonlyMap<string, number> = new Map()
): (N & { position: Point })[] {
  const depth = new Map<string, number>()
  const depthOf = (id: string, seen: Set<string>): number => {
    if (depth.has(id)) return depth.get(id)!
    if (seen.has(id)) return 0 // a circle
    seen.add(id)
    const d = Math.max(
      0,
      ...links
        .filter((link) => link.target === id)
        .map((link) => depthOf(link.source, seen) + 1)
    )
    depth.set(id, d)
    return d
  }
  // How far down each column is filled.
  const filled = new Map<number, number>()
  const places = nodes.map((node) => {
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
    tops[band] = tops[band - 1]! + tallest + BAND
  }
  return nodes.map((node, i) => {
    const { step, y } = places[i]!
    return {
      ...node,
      position: {
        x: (step % COLUMNS) * COLUMN,
        y: tops[Math.floor(step / COLUMNS)]! + y,
      },
    }
  })
}

export type Clip<N, L> = { nodes: N[]; links: L[] }

/** The picked nodes and the links between them. */
export function copy<N extends FlowItem, L extends FlowLink>(
  nodes: readonly N[],
  links: readonly L[],
  ids: Iterable<string>
): Clip<N, L> {
  const picked = new Set(ids)
  return {
    nodes: nodes.filter((n) => picked.has(n.id)),
    links: links.filter((l) => picked.has(l.source) && picked.has(l.target)),
  }
}

/** A copy with ids of its own, set a little apart from what it was copied from. */
export function paste<N extends FlowItem, L extends FlowLink>(
  clip: Clip<N, L>,
  /** Ids already in use. */
  taken: Iterable<string>,
  offset: Point = { x: 40, y: 40 }
): Clip<N, L> {
  const used = new Set(taken)
  const renamed = new Map<string, string>()
  for (const { id } of clip.nodes) {
    let n = 2
    while (used.has(`${id}-${n}`)) n++
    used.add(`${id}-${n}`)
    renamed.set(id, `${id}-${n}`)
  }
  return {
    nodes: clip.nodes.map((node) => ({
      ...node,
      id: renamed.get(node.id)!,
      position: node.position && {
        x: node.position.x + offset.x,
        y: node.position.y + offset.y,
      },
    })),
    links: clip.links.map((link) => ({
      ...link,
      source: renamed.get(link.source)!,
      target: renamed.get(link.target)!,
    })),
  }
}
