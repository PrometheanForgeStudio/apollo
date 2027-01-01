"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import { Typed } from "@workspace/flow/typed"

/** Words about the graph, written on the canvas. */
export function NoteCard({
  id,
  header,
  text,
  selected,
  onText,
}: {
  id: string
  /** The card's title and buttons. */
  header?: React.ReactNode
  text: string
  selected?: boolean
  onText: (text: string) => void
}) {
  const { t } = useTranslation("flow")
  return (
    <div
      className={cn(
        "grid w-64 gap-2 rounded-xl border bg-amber-500/10 p-3 shadow-sm",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      {header ? <div className="flex items-center gap-2">{header}</div> : null}
      <div className="nodrag nowheel">
        <Typed
          id={`note-${id}`}
          type="lines"
          label={t("noteText")}
          value={text}
          placeholder={t("noteText")}
          onCommit={onText}
        />
      </div>
    </div>
  )
}

export type Comment = { text: string; replies: string[]; resolved: boolean }

/** A comment pinned to the canvas: the first words, what was answered, and whether it is settled. */
export function CommentCard({
  id,
  header,
  text,
  replies,
  resolved,
  selected,
  onChange,
}: Comment & {
  id: string
  header?: React.ReactNode
  selected?: boolean
  onChange: (changed: Partial<Comment>) => void
}) {
  const { t } = useTranslation("flow")
  return (
    <div
      className={cn(
        "grid w-64 gap-2 rounded-xl rounded-bl-none border bg-card p-3 shadow-md",
        resolved && "opacity-60",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      {header ? <div className="flex items-center gap-2">{header}</div> : null}
      <div className="nodrag nowheel grid cursor-default gap-2">
        <Typed
          id={`comment-${id}`}
          type="lines"
          label={t("commentText")}
          value={text}
          placeholder={t("commentText")}
          onCommit={(next) => onChange({ text: next })}
        />
        {replies.map((reply, i) => (
          <p key={i} className="border-l-2 pl-2 text-xs break-words">
            {reply}
          </p>
        ))}
        {resolved ? null : (
          <Typed
            key={replies.length}
            id={`reply-${id}`}
            type="text"
            label={t("reply")}
            value=""
            placeholder={t("reply")}
            onCommit={(reply) =>
              reply && onChange({ replies: [...replies, reply] })
            }
          />
        )}
        <Button
          variant="outline"
          size="xs"
          onClick={() => onChange({ resolved: !resolved })}
        >
          {resolved ? t("reopen") : t("resolve")}
        </Button>
      </div>
    </div>
  )
}
