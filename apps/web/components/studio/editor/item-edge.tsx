"use client"

import {
  BaseEdge,
  type Edge,
  EdgeLabelRenderer,
  type EdgeProps,
  getBezierPath,
} from "@xyflow/react"
import { useTranslation } from "react-i18next"

export type ItemEdgeData = {
  item: number | "all"
  onPick: (item: number | "all") => void
}

// A list's length is only known when it has been made.
const NUMBERS = Array.from({ length: 16 }, (_, i) => i + 1)

/** A wire with a chip that says which items of a list go on. */
export function ItemEdge({
  id,
  data,
  style,
  markerEnd,
  ...at
}: EdgeProps<Edge<ItemEdgeData>>) {
  const { t } = useTranslation("studio")
  const [path, x, y] = getBezierPath(at)
  if (!data) return null
  const numbers =
    data.item === "all" || NUMBERS.includes(data.item)
      ? NUMBERS
      : [...NUMBERS, data.item]
  return (
    <>
      <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} />
      <EdgeLabelRenderer>
        <select
          className="nodrag nopan pointer-events-auto absolute rounded-full border bg-card px-2 py-0.5 text-xs shadow-sm"
          style={{
            transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`,
          }}
          aria-label={t("workflows.itemsOfList")}
          value={String(data.item)}
          onChange={(e) =>
            data.onPick(
              e.target.value === "all" ? "all" : Number(e.target.value)
            )
          }
        >
          <option value="all">{t("workflows.allItems")}</option>
          {numbers.map((n) => (
            <option key={n} value={n}>
              {t("workflows.itemNumber", { number: n })}
            </option>
          ))}
        </select>
      </EdgeLabelRenderer>
    </>
  )
}
