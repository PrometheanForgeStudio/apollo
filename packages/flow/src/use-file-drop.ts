import type * as React from "react"
import type { ReactFlowInstance } from "@xyflow/react"

import type { Point } from "@workspace/flow/graph"

/** Files dragged onto the canvas, with the place on the graph. Uploading them is the app's. */
export function useFileDrop(
  flow: React.RefObject<Pick<
    ReactFlowInstance,
    "screenToFlowPosition"
  > | null>,
  onFiles: (files: File[], at: Point) => void
) {
  return {
    onDragOver: (e: React.DragEvent) => {
      if (!e.dataTransfer.types.includes("Files")) return
      e.preventDefault()
      e.dataTransfer.dropEffect = "copy"
    },
    onDrop: (e: React.DragEvent) => {
      const files = [...e.dataTransfer.files]
      if (!files.length) return
      e.preventDefault()
      const at = flow.current?.screenToFlowPosition({
        x: e.clientX,
        y: e.clientY,
      })
      onFiles(files, at ?? { x: 0, y: 0 })
    },
  }
}
