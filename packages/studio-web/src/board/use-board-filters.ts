import * as React from "react"

import type { Task } from "@workspace/studio-web/types/tasks"

/** What the board is narrowed to. ⌘K or Ctrl+K goes to the search box. */
export function useBoardFilters() {
  const [search, setSearch] = React.useState("")
  const [role, setRole] = React.useState<string | null>(null)
  const [priority, setPriority] = React.useState("")
  const [person, setPerson] = React.useState("")
  const searchBox = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        searchBox.current?.focus()
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])

  const matching = (tasks: Task[]) => {
    const words = search.trim().toLowerCase()
    const shown = tasks.filter(
      (x) =>
        (role === null || x.role === role) &&
        (!priority || x.priority === priority) &&
        (!person || x.assignee === person) &&
        (!words ||
          [x.title, x.id, x.detail, ...(x.assets ?? [])]
            .join(" ")
            .toLowerCase()
            .includes(words))
    )
    return shown
  }

  return {
    search,
    setSearch,
    role,
    setRole,
    priority,
    setPriority,
    person,
    setPerson,
    searchBox,
    matching,
  }
}

export type BoardFilterState = ReturnType<typeof useBoardFilters>
