import * as React from "react"

import type { Graph } from "@/lib/studio/workflow"

const HISTORY = 100

type History = { past: Graph[]; now: Graph; future: Graph[] }

/** The graph and what it was before. Only the graph: never a run, a file or a decision. */
export function useHistory(initial: Graph) {
  const [history, setHistory] = React.useState<History>({
    past: [],
    now: initial,
    future: [],
  })
  const commit = React.useCallback(
    (next: (graph: Graph) => Graph) =>
      setHistory((h) => {
        const now = next(h.now)
        return JSON.stringify(now) === JSON.stringify(h.now)
          ? h
          : { past: [...h.past, h.now].slice(-HISTORY), now, future: [] }
      }),
    []
  )
  const undo = React.useCallback(
    () =>
      setHistory((h) =>
        h.past.length
          ? {
              past: h.past.slice(0, -1),
              now: h.past.at(-1)!,
              future: [h.now, ...h.future],
            }
          : h
      ),
    []
  )
  const redo = React.useCallback(
    () =>
      setHistory((h) =>
        h.future.length
          ? {
              past: [...h.past, h.now],
              now: h.future[0]!,
              future: h.future.slice(1),
            }
          : h
      ),
    []
  )
  return {
    graph: history.now,
    commit,
    undo,
    redo,
    canUndo: history.past.length > 0,
    canRedo: history.future.length > 0,
  }
}
