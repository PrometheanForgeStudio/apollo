/** The nodes a person marked, and the ones added last: kept in this browser. */
import * as React from "react"

const KEYS = {
  favourites: "apollo.nodes.favourites",
  recent: "apollo.nodes.recent",
} as const
const MOST_RECENT = 8
const listeners = new Set<() => void>()

function read(key: string): string {
  try {
    return window.localStorage.getItem(key) ?? "[]"
  } catch {
    return "[]" // storage can be turned off
  }
}

function write(key: string, types: string[]) {
  try {
    window.localStorage.setItem(key, JSON.stringify(types))
  } catch {
    return
  }
  listeners.forEach((changed) => changed())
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

export function remember(type: string) {
  const before = parse(read(KEYS.recent)).filter((t) => t !== type)
  write(KEYS.recent, [type, ...before].slice(0, MOST_RECENT))
}

export function toggleFavourite(type: string) {
  const marked = parse(read(KEYS.favourites))
  write(
    KEYS.favourites,
    marked.includes(type) ? marked.filter((t) => t !== type) : [...marked, type]
  )
}

export function useShortcuts() {
  return {
    favourites: useStored(KEYS.favourites),
    recent: useStored(KEYS.recent),
  }
}
