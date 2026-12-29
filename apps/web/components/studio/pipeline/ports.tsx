"use client"

import { Handle, Position } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { cn } from "@workspace/ui/lib/utils"
import { COLOUR } from "./kinds"
import { PORT } from "./layout"
import type { Port } from "./types"

/** One side's ports, each with its handle on the card's edge. */
export function Ports({
  ports,
  side,
}: {
  ports: Port[]
  side: "target" | "source"
}) {
  const left = side === "target"
  return (
    <ul className={cn("grid content-start", !left && "justify-items-end")}>
      {ports.map((port) => (
        <li
          key={port.name}
          className="relative font-mono text-[10px] text-muted-foreground"
          style={{ height: PORT, lineHeight: `${PORT}px` }}
        >
          <Handle
            id={port.name}
            type={side}
            position={left ? Position.Left : Position.Right}
            style={{
              [left ? "left" : "right"]: -13,
              width: 9,
              height: 9,
              border: `2px solid ${COLOUR[port.kind]}`,
              background: port.wired ? COLOUR[port.kind] : "var(--card)",
            }}
          />
          {port.name}
        </li>
      ))}
    </ul>
  )
}
