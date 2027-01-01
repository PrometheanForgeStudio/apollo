/** What the editor asks of the app around it. */
import type * as React from "react"

import type { Family } from "@workspace/flow/node-wheel"
import type { Shortcuts } from "@workspace/flow/shortcuts"

import type { EditorExtensions } from "@workspace/flow-editor/extensions"

export type NodeIcons = Record<
  string,
  React.ComponentType<{ className?: string }>
>

export type EditorHost = {
  /** Where marked and lately added node types are kept. */
  shortcuts: Shortcuts
  /** The node wheel's families, for the node types there are. */
  families: (types: string[]) => Family[]
  /** A node's icon, by the first word of its type. */
  icons: NodeIcons
  files: {
    /** Of files dropped together, the one they are about. */
    main: (files: File[]) => File
    /** Takes in dropped files: the node that reads them, or `null` when none does. */
    read: (
      files: File[],
      main: File
    ) => Promise<{ type: string; params: Record<string, unknown> } | null>
  }
  /** What the app adds to the editor, such as for installed plugins. */
  extensions?: EditorExtensions
  done: (title: string) => void
  failed: (error: unknown) => void
}

/** What a node shows of a run needs this much for its card; the rest is the app's. */
export type RunState = { status: string; state?: { waiting?: unknown } }
