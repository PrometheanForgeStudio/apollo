import * as React from "react"
import { useTranslation } from "react-i18next"
import { type Node, type NodeProps, NodeResizer } from "@xyflow/react"

import { cn } from "@workspace/ui/lib/utils"

import type { Group } from "@/lib/studio/workflow"
import { changeGroup } from "@/lib/studio/workflow-edit"
import { EditorContext } from "./editor-context"
import { Typed } from "./typed"

// Not "group": React Flow styles a node type of that name itself.
export type GroupNode = Node<{ group: Group }, "frame">

/** The id a group has on the canvas, apart from any node's. */
export const GROUP = "group:"

export function GroupBox({ data: { group }, selected }: NodeProps<GroupNode>) {
  const { t } = useTranslation("studio")
  const editor = React.useContext(EditorContext)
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
          editor?.commit((g) =>
            changeGroup(g, group.id!, {
              x: Math.round(box.x),
              y: Math.round(box.y),
              width: Math.round(box.width),
              height: Math.round(box.height),
            })
          )
        }
      />
      <div className="nodrag m-2 max-w-60">
        <Typed
          id={`group-title-${group.id}`}
          type="text"
          label={t("workflows.groupTitle")}
          value={group.title ?? ""}
          placeholder={t("workflows.groupTitle")}
          onCommit={(title) =>
            editor?.commit((g) => changeGroup(g, group.id!, { title }))
          }
        />
      </div>
    </div>
  )
}
