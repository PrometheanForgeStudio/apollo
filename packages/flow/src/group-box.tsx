"use client"

import { useTranslation } from "react-i18next"
import { NodeResizer } from "@xyflow/react"

import { cn } from "@workspace/ui/lib/utils"

import { Typed } from "@workspace/flow/typed"

export type Box = { x: number; y: number; width: number; height: number }

/** A titled box behind nodes. React Flow styles a node type named "group" itself: use another name. */
export function GroupBox({
  id,
  title,
  selected,
  onTitle,
  onResize,
}: {
  id: string
  title: string
  selected?: boolean
  onTitle: (title: string) => void
  /** The new place and size, in whole pixels. */
  onResize: (box: Box) => void
}) {
  const { t } = useTranslation("flow")
  return (
    <div
      className={cn(
        "size-full rounded-xl border-2 border-dashed bg-muted/30",
        selected && "border-primary"
      )}
    >
      <NodeResizer
        isVisible={!!selected}
        minWidth={160}
        minHeight={80}
        onResizeEnd={(_, box) =>
          onResize({
            x: Math.round(box.x),
            y: Math.round(box.y),
            width: Math.round(box.width),
            height: Math.round(box.height),
          })
        }
      />
      <div className="nodrag m-2 max-w-60">
        <Typed
          id={`group-title-${id}`}
          type="text"
          label={t("groupTitle")}
          value={title}
          placeholder={t("groupTitle")}
          onCommit={onTitle}
        />
      </div>
    </div>
  )
}
