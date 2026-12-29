import * as React from "react"
import { useTranslation } from "react-i18next"

import { cn } from "@workspace/ui/lib/utils"

import { change, type GraphNode } from "@/lib/studio/workflow"
import { EditorContext } from "./editor-context"
import { Typed } from "./typed"

/** Words about the graph, written on the canvas. */
export function NoteCard({
  node,
  selected,
}: {
  node: GraphNode
  selected: boolean
}) {
  const { t } = useTranslation("studio")
  const editor = React.useContext(EditorContext)
  return (
    <div
      className={cn(
        "grid w-64 gap-2 rounded-xl border bg-amber-500/10 p-3 shadow-sm",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <span className="text-sm font-medium">
        {node.title ?? t("workflows.note")}
      </span>
      <div className="nodrag nowheel">
        <Typed
          id={`note-${node.id}`}
          type="lines"
          label={t("workflows.noteText")}
          value={String(node.params?.text ?? "")}
          placeholder={t("workflows.noteText")}
          onCommit={(text) =>
            editor?.commit((g) =>
              change(g, node.id, { params: text ? { text } : {} })
            )
          }
        />
      </div>
    </div>
  )
}
