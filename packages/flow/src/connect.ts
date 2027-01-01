/** What happens around wires: letting one go on nothing, moving one and pulling one off. */
import * as React from "react"
import type {
  Connection,
  Edge,
  OnConnectEnd,
  ReactFlowInstance,
} from "@xyflow/react"

import type { Point } from "@workspace/flow/graph"

/** A wire let go on nothing: where it came from and what it carries. */
export type Wire = {
  node: string
  port: string
  from: "source" | "target"
  type: string
}

/** A node being added on the canvas: by right-click, or by a wire let go on nothing. */
export type Adding = {
  /** On the screen, for a menu, and on the graph, for the node. */
  screen: Point
  at: Point
  wire?: Wire
  /** Looking by name. */
  search?: boolean
}

type Pointer = { clientX: number; clientY: number }

export function useAddMenu(
  flow: React.RefObject<Pick<
    ReactFlowInstance,
    "screenToFlowPosition"
  > | null>
) {
  const [adding, setAdding] = React.useState<Adding>()
  return {
    adding,
    open(point: Pointer, wire?: Wire) {
      if (!flow.current) return
      const screen = { x: point.clientX, y: point.clientY }
      setAdding({
        screen,
        at: flow.current.screenToFlowPosition(screen),
        wire,
      })
    },
    search: () => setAdding((a) => a && { ...a, search: true }),
    close: () => setAdding(undefined),
  }
}

/** What a wire that was let go on the empty canvas asks for, if it was. */
export function droppedWire(
  event: Parameters<OnConnectEnd>[0],
  state: Parameters<OnConnectEnd>[1],
  /** What a port carries; nothing when the app does not know. */
  typeOf: (
    node: string,
    port: string,
    from: "source" | "target"
  ) => string | undefined
): { point: Pointer; wire: Wire } | null {
  const { fromNode, fromHandle } = state
  if (!fromNode || !fromHandle?.id) return null
  if (!(event.target as Element).classList.contains("react-flow__pane"))
    return null
  const from = fromHandle.type
  const type = typeOf(fromNode.id, fromHandle.id, from)
  if (!type) return null
  return {
    point: "changedTouches" in event ? event.changedTouches[0]! : event,
    wire: { node: fromNode.id, port: fromHandle.id, from, type },
  }
}

/** An edge dragged off its end: moved to another port, or removed when let go on nothing. */
export function useReconnect<E extends Edge = Edge>({
  onMove,
  onRemove,
}: {
  onMove: (old: E, connection: Connection) => void
  onRemove: (old: E) => void
}) {
  const moving = React.useRef(false)
  return {
    /** True while an edge is being moved: its end is not a new wire. */
    moving: () => moving.current,
    handlers: {
      onReconnectStart: () => {
        moving.current = true
      },
      onReconnect: (old: E, connection: Connection) => {
        moving.current = false
        onMove(old, connection)
      },
      onReconnectEnd: (_: unknown, old: E) => {
        if (moving.current) onRemove(old)
        moving.current = false
      },
    },
  }
}
