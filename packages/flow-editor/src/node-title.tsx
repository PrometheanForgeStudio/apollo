import * as React from "react"
import { useTranslation } from "react-i18next"

import { change, type GraphNode } from "@workspace/flow-editor/model/workflow"
import { EditorContext } from "@workspace/flow-editor/editor-context"
import { Typed } from "@workspace/flow/typed"

/** A node's name on its card: a field while the node is selected. */
export function NodeTitle({
  node,
  fallback,
  selected,
}: {
  node: GraphNode
  /** What it is called when it has no title of its own. */
  fallback: string
  selected: boolean
}) {
  const { t } = useTranslation("flowEditor")
  const editor = React.useContext(EditorContext)
  if (!selected || !editor)
    return (
      <span className="truncate text-sm font-medium">
        {node.title ?? fallback}
      </span>
    )
  return (
    <span className="nodrag">
      <Typed
        id={`title-${node.id}`}
        type="text"
        label={t("title")}
        value={node.title ?? ""}
        placeholder={fallback}
        onCommit={(title) =>
          editor.commit((g) =>
            change(g, node.id, { title: title || undefined })
          )
        }
      />
    </span>
  )
}
