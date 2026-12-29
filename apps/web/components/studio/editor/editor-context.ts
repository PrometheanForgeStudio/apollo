import * as React from "react"

import type { Graph, NodeKinds } from "@/lib/studio/workflow"
import type { Commit } from "./node-settings"

/** What the cards on the canvas edit. */
export const EditorContext = React.createContext<{
  graph: Graph
  kinds: NodeKinds
  commit: Commit
  /** Show every node's settings on the node. */
  settings: boolean
  /** Show what is inside a subgraph. */
  open: (name: string) => void
} | null>(null)
