import * as React from "react"

import { view, writeBack, type NodeKinds } from "@/lib/studio/workflow"
import { allIds, prune, withSubgraphs } from "@/lib/studio/subgraphs"
import type { Commit } from "./node-settings"
import type { useHistory } from "./use-history"

/** What the canvas shows: the workflow, or a subgraph that was opened, to any depth. */
export function useScope(
  history: ReturnType<typeof useHistory>,
  types: NodeKinds
) {
  const whole = history.graph
  const commitWhole = history.commit
  const [opened, setOpened] = React.useState<string[]>([])
  // Undo can take away what was open.
  const path = opened.filter((name) => whole.subgraphs?.[name])
  const name = path.at(-1) ?? ""
  const graph = React.useMemo(() => view(whole, name), [whole, name])
  const kinds = React.useMemo(() => withSubgraphs(types, whole), [types, whole])
  const commit: Commit = React.useCallback(
    (next) =>
      commitWhole((g) => prune(writeBack(g, name, next(view(g, name))))),
    [commitWhole, name]
  )
  return {
    whole,
    graph,
    kinds,
    commit,
    /** The subgraph open now; empty for the workflow. */
    name,
    path,
    /** Ids used anywhere, for a new node to stay clear of. */
    taken: () => allIds(whole),
    open: (next: string) => setOpened([...path, next]),
    /** Back to the workflow (0), or to the subgraph that far in. */
    up: (depth: number) => setOpened(path.slice(0, depth)),
  }
}
