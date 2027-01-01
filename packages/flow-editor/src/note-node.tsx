import * as React from "react"
import { useTranslation } from "react-i18next"

import { CommentCard, NoteCard } from "@workspace/flow/note-card"

import { EditorContext } from "@workspace/flow-editor/editor-context"
import { change, type GraphNode } from "@workspace/flow-editor/model/workflow"
import { NodeActions } from "@workspace/flow-editor/node-actions"
import { NodeTitle } from "@workspace/flow-editor/node-title"

/** Words about the graph, written on the canvas: a note, or a comment that can be answered. */
export function NoteNode({
  node,
  selected,
}: {
  node: GraphNode
  selected: boolean
}) {
  const { t } = useTranslation("flowEditor")
  const editor = React.useContext(EditorContext)
  const comment = node.type === "utility.comment"
  const header = (
    <>
      <span className="grid min-w-0 flex-1">
        <NodeTitle
          node={node}
          fallback={comment ? t("comment") : t("note")}
          selected={selected}
        />
      </span>
      <NodeActions node={node} kind={editor?.kinds[node.type]} />
    </>
  )
  const write = (params: Record<string, unknown>) =>
    editor?.commit((g) => change(g, node.id, { params }))
  const text = String(node.params?.text ?? "")
  if (!comment)
    return (
      <NoteCard
        id={node.id}
        header={header}
        text={text}
        selected={selected}
        onText={(next) => write(next ? { text: next } : {})}
      />
    )
  return (
    <CommentCard
      id={node.id}
      header={header}
      text={text}
      replies={
        Array.isArray(node.params?.replies)
          ? node.params.replies.map(String)
          : []
      }
      resolved={node.params?.resolved === true}
      selected={selected}
      onChange={(changed) => write({ ...node.params, ...changed })}
    />
  )
}
