"use client"

import {
  BaseEdge,
  type Edge,
  EdgeLabelRenderer,
  type EdgeProps,
  getBezierPath,
} from "@xyflow/react"

export type ChoiceEdgeData = {
  value: string
  options: { value: string; label: string }[]
  /** Names the chooser for screen readers. */
  label: string
  onPick: (value: string) => void
}

/** A wire with a chip to choose something about what passes along it. */
export function ChoiceEdge({
  id,
  data,
  style,
  markerEnd,
  ...at
}: EdgeProps<Edge<ChoiceEdgeData>>) {
  const [path, x, y] = getBezierPath(at)
  if (!data) return null
  return (
    <>
      <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} />
      <EdgeLabelRenderer>
        <select
          className="nodrag nopan pointer-events-auto absolute rounded-full border bg-card px-2 py-0.5 text-xs shadow-sm"
          style={{
            transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`,
          }}
          aria-label={data.label}
          value={data.value}
          onChange={(e) => data.onPick(e.target.value)}
        >
          {data.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </EdgeLabelRenderer>
    </>
  )
}
