"use client"

import {
  Background,
  type Edge,
  MiniMap,
  type Node,
  ReactFlow,
  type ReactFlowProps,
  SelectionMode,
} from "@xyflow/react"
import "@xyflow/react/style.css"

/** Dragging the empty canvas moves it, or draws a selection. */
export type Tool = "pan" | "select"

/** The whole graph, clear of the toolbar at its foot. */
export const FIT = {
  maxZoom: 1,
  padding: { top: "24px", right: "24px", bottom: "80px", left: "24px" },
} as const

/** React Flow set up for editing a graph. Anything it takes can be given or replaced. */
export function FlowCanvas<N extends Node = Node, E extends Edge = Edge>({
  tool = "pan",
  snap,
  map,
  mapColor,
  children,
  ...props
}: ReactFlowProps<N, E> & {
  tool?: Tool
  /** Place nodes on a grid. */
  snap?: boolean
  /** Show the minimap. */
  map?: boolean
  /** The colour a node has on the minimap. */
  mapColor?: (node: N) => string
}) {
  return (
    <ReactFlow<N, E>
      panOnDrag={tool === "pan"}
      selectionOnDrag={tool === "select"}
      selectionMode={SelectionMode.Partial}
      snapToGrid={snap}
      snapGrid={[20, 20]}
      deleteKeyCode={["Backspace", "Delete"]}
      fitView
      fitViewOptions={FIT}
      minZoom={0.2}
      // The app's theme, not the system's.
      style={{ colorScheme: "inherit" }}
      {...props}
    >
      <Background />
      {map ? (
        <MiniMap<N>
          pannable
          zoomable
          className="max-lg:hidden"
          style={{ width: 160, height: 110 }}
          nodeColor={mapColor}
        />
      ) : null}
      {children}
    </ReactFlow>
  )
}
