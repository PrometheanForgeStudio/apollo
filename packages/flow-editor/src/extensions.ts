/**
 * What an app can add to the editor: node menu entries, toolbar buttons, a body on a node's
 * card, its own field for a setting, and being told what happens. The editor does not know
 * where these come from; whoever supplies them keeps their failures to themselves.
 */
import * as React from "react"

import type { Graph, GraphNode } from "@workspace/flow-editor/model/workflow"

type Icon = React.ComponentType<{ className?: string }>

/** A node as an extension sees it: a copy, with the one way to change it. */
export type ExtensionNode = {
  id: string
  type: string
  params: Record<string, unknown>
  setParam: (name: string, value: unknown) => void
}

export type EditorEvent =
  | { type: "added" | "removed"; node: { id: string; type: string } }
  | {
      type: "connected"
      source: string
      sourcePort: string
      target: string
      targetPort: string
    }
  | { type: "run"; node: string; status: string }

export type EditorExtensions = {
  nodeMenu: {
    key: string
    title: string
    icon?: Icon
    /** The node types it is offered on; all when absent. */
    types?: string[]
    run: (node: ExtensionNode) => void
  }[]
  toolbar: {
    key: string
    title: string
    icon?: Icon
    run: (graph: Graph) => void
  }[]
  /** Drawn on the cards of one node type. */
  bodies: {
    key: string
    type: string
    render: (node: ExtensionNode) => React.ReactNode
  }[]
  /** Takes the place of the field for one setting of one node type. */
  widgets: {
    type: string
    param: string
    render: (field: {
      id: string
      value: unknown
      onChange: (value: unknown) => void
    }) => React.ReactNode
  }[]
  events?: (event: EditorEvent) => void
}

export const NO_EXTENSIONS: EditorExtensions = {
  nodeMenu: [],
  toolbar: [],
  bodies: [],
  widgets: [],
}

export const ExtensionsContext = React.createContext(NO_EXTENSIONS)

export function extensionNode(
  node: GraphNode,
  setParam: ExtensionNode["setParam"]
): ExtensionNode {
  return {
    id: node.id,
    type: node.type,
    params: structuredClone(node.params ?? {}),
    setParam,
  }
}
