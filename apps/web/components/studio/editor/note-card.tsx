import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import { change, type GraphNode } from "@/lib/studio/workflow"
import { EditorContext } from "./editor-context"
import { NodeActions } from "./node-actions"
import { NodeTitle } from "./node-title"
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
  if (node.type === "utility.comment")
    return <CommentCard node={node} selected={selected} />
  return (
    <div
      className={cn(
        "grid w-64 gap-2 rounded-xl border bg-amber-500/10 p-3 shadow-sm",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <div className="flex items-center gap-2">
        <span className="grid min-w-0 flex-1">
          <NodeTitle
            node={node}
            fallback={t("workflows.note")}
            selected={selected}
          />
        </span>
        <NodeActions node={node} kind={editor?.kinds[node.type]} />
      </div>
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

/** A comment pinned to the canvas: the first words, what was answered, and whether it is settled. */
function CommentCard({
  node,
  selected,
}: {
  node: GraphNode
  selected: boolean
}) {
  const { t } = useTranslation("studio")
  const editor = React.useContext(EditorContext)
  const text = String(node.params?.text ?? "")
  const replies = Array.isArray(node.params?.replies)
    ? node.params.replies.map(String)
    : []
  const resolved = node.params?.resolved === true
  const write = (patch: Record<string, unknown>) =>
    editor?.commit((g) =>
      change(g, node.id, { params: { ...node.params, ...patch } })
    )
  return (
    <div
      className={cn(
        "grid w-64 gap-2 rounded-xl rounded-bl-none border bg-card p-3 shadow-md",
        resolved && "opacity-60",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <div className="flex items-center gap-2">
        <span className="grid min-w-0 flex-1">
          <NodeTitle
            node={node}
            fallback={t("workflows.comment")}
            selected={selected}
          />
        </span>
        <NodeActions node={node} kind={editor?.kinds[node.type]} />
      </div>
      <div className="nodrag nowheel grid cursor-default gap-2">
        <Typed
          id={`comment-${node.id}`}
          type="lines"
          label={t("workflows.commentText")}
          value={text}
          placeholder={t("workflows.commentText")}
          onCommit={(next) => write({ text: next })}
        />
        {replies.map((reply, i) => (
          <p key={i} className="border-l-2 pl-2 text-xs break-words">
            {reply}
          </p>
        ))}
        {resolved ? null : (
          <Typed
            key={replies.length}
            id={`reply-${node.id}`}
            type="text"
            label={t("workflows.reply")}
            value=""
            placeholder={t("workflows.reply")}
            onCommit={(reply) =>
              reply && write({ replies: [...replies, reply] })
            }
          />
        )}
        <Button
          variant="outline"
          size="xs"
          onClick={() => write({ resolved: !resolved })}
        >
          {resolved ? t("workflows.reopen") : t("workflows.resolve")}
        </Button>
      </div>
    </div>
  )
}
