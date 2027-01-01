import * as React from "react"

const HISTORY = 100

type History<T> = { past: T[]; now: T; future: T[] }

/** A value and what it was before. Keep in it only what undo should bring back. */
export function useHistory<T>(initial: T) {
  const [history, setHistory] = React.useState<History<T>>({
    past: [],
    now: initial,
    future: [],
  })
  const commit = React.useCallback(
    (next: (value: T) => T) =>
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
    value: history.now,
    commit,
    undo,
    redo,
    canUndo: history.past.length > 0,
    canRedo: history.future.length > 0,
  }
}
