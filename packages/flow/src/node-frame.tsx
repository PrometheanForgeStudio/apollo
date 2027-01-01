import * as React from "react"
import { Handle, Position } from "@xyflow/react"

import { cn } from "@workspace/ui/lib/utils"

/** A port as it is drawn. What may join it is for the app to say. */
export type PortSpec = {
  name: string
  colour: string
  /** `false` draws it hollow. */
  wired?: boolean
}

export function PortHandle({
  name,
  colour,
  wired = true,
  side,
  top,
}: PortSpec & {
  side: "target" | "source"
  /** Where on its row; in the middle when not said. */
  top?: number
}) {
  const left = side === "target"
  return (
    <Handle
      id={name}
      type={side}
      position={left ? Position.Left : Position.Right}
      style={{
        [left ? "left" : "right"]: -13,
        ...(top === undefined ? {} : { top }),
        width: 11,
        height: 11,
        border: `2px solid ${colour}`,
        background: wired ? colour : "var(--card)",
      }}
    />
  )
}

/** One side's ports, each with its handle on the card's edge. */
export function Ports({
  ports,
  side,
}: {
  ports: PortSpec[]
  side: "target" | "source"
}) {
  const left = side === "target"
  return (
    <ul className={cn("grid content-start", !left && "justify-items-end")}>
      {ports.map((port) => (
        <li
          key={port.name}
          className="relative font-mono text-xs leading-6 text-muted-foreground"
        >
          <PortHandle {...port} side={side} />
          {port.name}
        </li>
      ))}
    </ul>
  )
}

/** Inputs on the left, outputs on the right. */
export function NodePorts({
  inputs,
  outputs,
}: {
  inputs: PortSpec[]
  outputs: PortSpec[]
}) {
  return (
    <div className="flex justify-between gap-2 p-3">
      <Ports ports={inputs} side="target" />
      <Ports ports={outputs} side="source" />
    </div>
  )
}

/** A node's card: a header tinted by its kind, then whatever the app puts in it. */
export function NodeFrame({
  tint,
  icon,
  title,
  subtitle,
  actions,
  selected,
  className,
  children,
}: {
  tint: string
  icon?: React.ReactNode
  title: React.ReactNode
  subtitle?: React.ReactNode
  /** Buttons at the right of the header; give them `nodrag nopan`. */
  actions?: React.ReactNode
  selected?: boolean
  /** How the node stands: running, failed, switched off. */
  className?: string
  children?: React.ReactNode
}) {
  return (
    <div
      className={cn(
        "w-64 rounded-xl border bg-card text-card-foreground shadow-sm",
        className,
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <div
        className="flex items-center gap-2 rounded-t-xl border-b px-3 py-2"
        style={{ background: `color-mix(in oklab, ${tint} 14%, transparent)` }}
      >
        {icon ? (
          <span className="shrink-0 [&_svg]:size-4" style={{ color: tint }}>
            {icon}
          </span>
        ) : null}
        <span className="grid min-w-0 flex-1">
          {title}
          {subtitle ? (
            <span className="truncate font-mono text-xs text-muted-foreground">
              {subtitle}
            </span>
          ) : null}
        </span>
        {actions}
      </div>
      {children}
    </div>
  )
}
