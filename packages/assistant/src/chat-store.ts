/**
 * What has to outlast the chat component: it goes away with its screen, and comes back. Kept
 * in memory, and for this tab in `sessionStorage` so a reload keeps it too.
 */

const held = new Map<string, unknown>()

export function recall<T>(name: string, empty: T): T {
  if (held.has(name)) return held.get(name) as T
  if (typeof window === "undefined") return empty
  const stored = sessionStorage.getItem(`assistant.${name}`)
  return stored ? (JSON.parse(stored) as T) : empty
}

export function remember(name: string, value: unknown) {
  held.set(name, value)
  try {
    sessionStorage.setItem(`assistant.${name}`, JSON.stringify(value))
  } catch {
    // Too big for the browser's storage, as pictures can be: kept in memory only.
    sessionStorage.removeItem(`assistant.${name}`)
  }
}

const openers = new Set<(id: string) => void>()

/** Asks for a chat to be shown: by a chat that is on screen now, or the next one. */
export function openChat(id: string) {
  remember("open", id)
  openers.forEach((open) => open(id))
}

export function onOpenChat(open: (id: string) => void) {
  openers.add(open)
  return () => void openers.delete(open)
}

let watched: string | null = null

/** The chat the person can see, so its reply ending is no news. */
export function watching(id: string | null) {
  watched = id
}

export function isWatching(id: string) {
  return watched === id && document.visibilityState === "visible"
}
