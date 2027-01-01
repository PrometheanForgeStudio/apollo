import * as React from "react"

import type { Graph, NodeKinds } from "@workspace/flow-editor/model/workflow"
import type { Commit } from "@workspace/flow-editor/node-settings"

/** What the cards on the canvas edit. */
export const EditorContext = React.createContext<{
  graph: Graph
  kinds: NodeKinds
  commit: Commit
  /** Show every node's settings on the node; each node can fold its own away. */
  settings: boolean
  /** Ids used where this view does not see. */
  taken: () => string[]
  /** Set inside a subgraph: its name, the whole graph's view and how to change that. */
  inside?: { name: string; commit: Commit }
  /** Show what is inside a subgraph. */
  open: (name: string) => void
} | null>(null)
