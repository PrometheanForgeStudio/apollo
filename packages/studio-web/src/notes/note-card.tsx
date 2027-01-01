"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { MapPinIcon } from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { apiUrl } from "@workspace/studio-web/api"
import type { Note } from "@workspace/studio-web/types/reviews"

export function NoteCard({
  asset,
  note,
  reply,
  setReplies,
  send,
  busy,
  onCompare,
  renderAfter,
}: {
  asset: string
  note: Note
  reply: string | undefined
  setReplies: React.Dispatch<React.SetStateAction<Record<string, string>>>
  send: (path: string, method: string, body: unknown) => Promise<boolean>
  busy: boolean
  onCompare: (before: string, after: string) => void
  renderAfter?: (note: Note, version: string) => React.ReactNode
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <div id={`note-${note.id}`} className="grid gap-1.5 rounded-lg border p-2">
      <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <span className="font-mono">{note.id}</span>
        <Badge variant={note.state === "open" ? "default" : "secondary"}>
          {t(`changeNotes.states.${note.state}`)}
        </Badge>
        <span>
          {t("changeNotes.on", { version: note.version })}
          {note.changed_in
            ? `, ${t("changeNotes.changedIn", { version: note.changed_in })}`
            : ""}
        </span>
        {note.point ? <MapPinIcon className="size-3" /> : null}
        {note.object ? (
          <span className="font-mono">
            {note.object}
            {note.material ? ` · ${note.material}` : ""}
          </span>
        ) : null}
      </div>
      <p className="text-sm whitespace-pre-wrap">{note.text}</p>
      {note.screenshot || note.closeup ? (
        <div className="flex flex-wrap items-start gap-1">
          {[
            note.screenshot ? "" : null,
            note.closeup ? "?closeup=true" : null,
          ].map((query) =>
            query === null ? null : (
              <a
                key={query}
                href={apiUrl(`/assets/${asset}/notes/${note.id}/shot${query}`)}
                target="_blank"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={apiUrl(`/assets/${asset}/notes/${note.id}/shot${query}`)}
                  alt={
                    query
                      ? t("changeNotes.closeUp", { note: note.id })
                      : t("changeNotes.viewFrom", { note: note.id })
                  }
                  className="checker max-h-24 rounded-md"
                />
              </a>
            )
          )}
        </div>
      ) : null}
      {note.changed_in && note.state !== "waiting" && note.camera
        ? renderAfter?.(note, note.changed_in)
        : null}
      {note.replies.map((reply, i) => (
        <p key={i} className="border-l-2 pl-2 text-sm whitespace-pre-wrap">
          <span className="text-muted-foreground">{reply.by}: </span>
          {reply.text}
        </p>
      ))}
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          const text = reply?.trim()
          if (text && (await send(`/${note.id}/reply`, "POST", { text })))
            setReplies((all) => ({ ...all, [note.id]: "" }))
        }}
      >
        <Input
          value={reply ?? ""}
          onChange={(e) =>
            setReplies((all) => ({ ...all, [note.id]: e.target.value }))
          }
          placeholder={t("changeNotes.reply")}
          aria-label={t("changeNotes.replyTo", { note: note.id })}
        />
      </form>
      <div className="flex flex-wrap gap-1">
        {note.changed_in ? (
          <Button
            size="xs"
            variant="outline"
            onClick={() => onCompare(note.version, note.changed_in!)}
          >
            {t("changeNotes.beforeAfter")}
          </Button>
        ) : null}
        {(note.status === "open"
          ? ([
              ["done", "done"],
              ["declined", "drop"],
            ] as const)
          : ([["open", "reopen"]] as const)
        ).map(([status, label]) => (
          <Button
            key={status}
            size="xs"
            variant="ghost"
            disabled={busy}
            onClick={() => send(`/${note.id}`, "PUT", { status })}
          >
            {t(`changeNotes.${label}`)}
          </Button>
        ))}
      </div>
    </div>
  )
}
