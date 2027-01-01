// What the page on screen tells the agent beside it. A page with more to say than its address
// publishes it here.
import * as React from "react"

export type PageContext = {
  /** Shown above the message box. */
  label: string
  /** Sent with the message as `name`; may save first, so the agent reads what is shown. */
  attach: () => Promise<{ name: string; text: string }>
}

const listeners = new Set<() => void>()
let published: PageContext | undefined

function set(next: PageContext | undefined) {
  published = next
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export const usePublishedContext = () =>
  React.useSyncExternalStore(
    subscribe,
    () => published,
    () => undefined
  )

/** For a page: `attach` is the latest one given when it is called. */
export function usePageContext(label: string, attach: PageContext["attach"]) {
  const latest = React.useRef(attach)
  React.useEffect(() => {
    latest.current = attach
  })
  React.useEffect(() => {
    set({ label, attach: () => latest.current() })
    return () => set(undefined)
  }, [label])
}
