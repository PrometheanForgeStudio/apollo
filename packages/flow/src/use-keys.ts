import * as React from "react"

/** Typing keeps its own undo, and a dialog has its own keys. */
const typing = (target: EventTarget | null) =>
  target instanceof Element &&
  !!target.closest("input, textarea, [contenteditable], [role=dialog]")

/**
 * Keys held with Ctrl or ⌘, by name: `z`, `shift+z`. A name without `shift+` also answers
 * with shift held, unless the shifted one is given.
 */
export function useKeys(keys: Record<string, (() => void) | undefined>) {
  const onKey = React.useEffectEvent((e: KeyboardEvent) => {
    if (!(e.metaKey || e.ctrlKey) || typing(e.target)) return
    const key = e.key.toLowerCase()
    const run = (e.shiftKey && keys[`shift+${key}`]) || keys[key]
    if (!run) return
    run()
    e.preventDefault()
  })
  React.useEffect(() => {
    const listen = (e: KeyboardEvent) => onKey(e)
    window.addEventListener("keydown", listen)
    return () => window.removeEventListener("keydown", listen)
  }, [])
}
