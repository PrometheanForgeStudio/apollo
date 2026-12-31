/** The node types a person marked, and the ones added last: kept in this browser. */
import * as React from "react"

const MOST_RECENT = 8

function read(key: string): string {
  try {
    return window.localStorage.getItem(key) ?? "[]"
  } catch {
    return "[]" // storage can be turned off
  }
}

function parse(text: string): string[] {
  try {
    const value: unknown = JSON.parse(text)
    return Array.isArray(value)
      ? value.filter((v) => typeof v === "string")
      : []
  } catch {
    return []
  }
}

/** One store, kept under `<prefix>.favourites` and `<prefix>.recent`. Make it once. */
export function createShortcuts(prefix: string) {
  const keys = {
    favourites: `${prefix}.favourites`,
    recent: `${prefix}.recent`,
  }
  const listeners = new Set<() => void>()

  function write(key: string, types: string[]) {
    try {
      window.localStorage.setItem(key, JSON.stringify(types))
    } catch {
      return
    }
    listeners.forEach((changed) => changed())
  }

  function subscribe(changed: () => void) {
    listeners.add(changed)
    return () => void listeners.delete(changed)
  }

  function useStored(key: string): string[] {
    const text = React.useSyncExternalStore(
      subscribe,
      () => read(key),
      () => "[]"
    )
    return React.useMemo(() => parse(text), [text])
  }

  return {
    remember(type: string) {
      const before = parse(read(keys.recent)).filter((t) => t !== type)
      write(keys.recent, [type, ...before].slice(0, MOST_RECENT))
    },
    toggleFavourite(type: string) {
      const marked = parse(read(keys.favourites))
      write(
        keys.favourites,
        marked.includes(type)
          ? marked.filter((t) => t !== type)
          : [...marked, type]
      )
    },
    useShortcuts: () => ({
      favourites: useStored(keys.favourites),
      recent: useStored(keys.recent),
    }),
  }
}

export type Shortcuts = ReturnType<typeof createShortcuts>

/** A node type as the picker and the wheel list it, by its id: `family.name`. */
export type NodeChoices = Record<string, { title: string }>
