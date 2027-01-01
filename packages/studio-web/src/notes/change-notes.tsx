"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { MapPinIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { studio } from "@workspace/studio-web/api"
import type { Draft, Note } from "@workspace/studio-web/types/reviews"
import { AssetChat } from "@workspace/studio-web/notes/asset-chat"
import { failed } from "@workspace/studio-web/ui"
import { DraftForm } from "@workspace/studio-web/notes/draft-form"
import { NoteCard } from "@workspace/studio-web/notes/note-card"

export function ChangeNotes({
  asset,
  version,
  notes,
  draft,
  onDraft,
  onChanged,
  onCompare,
  request,
  renderAfter,
}: {
  asset: string
  version: string
  notes: Note[]
  draft: Draft | null
  onDraft: (draft: Draft | null) => void
  onChanged: () => void
  /** Show a note's version beside the one made for it. */
  onCompare: (before: string, after: string) => void
  /** What to ask the asset's agent, about the notes still open. */
  request: (asset: string, version: string, notes: string[]) => string
  /** The version made for a note, drawn on the note. */
  renderAfter?: (note: Note, version: string) => React.ReactNode
}) {
  const { t } = useTranslation("studioWeb")
  const [replies, setReplies] = React.useState<Record<string, string>>({})
  const [busy, setBusy] = React.useState(false)
  const open = notes.filter((n) => n.state === "open")
  async function send(path: string, method: string, body: unknown) {
    setBusy(true)
    try {
      await studio(`/assets/${asset}/notes${path}`, { method, body })
      onChanged()
      return true
    } catch (e) {
      failed(e)
      return false
    } finally {
      setBusy(false)
    }
  }

  async function keep(note: string, image: string, closeup: boolean) {
    const { path } = await studio<{ path: string }>(
      "/uploads?name=note-view.png",
      { method: "PUT", file: await (await fetch(image)).blob() }
    )
    await studio(
      `/assets/${asset}/notes/${note}/shot${closeup ? "?closeup=true" : ""}`,
      { method: "PUT", body: { path } }
    )
  }

  async function addNote({ shot, close, hit, ...rest }: Draft) {
    setBusy(true)
    try {
      const note = await studio<Note>(`/assets/${asset}/notes`, {
        method: "POST",
        body: {
          version,
          ...rest,
          detail: hit && {
            normal: hit.normal,
            object: hit.object,
            material: hit.material,
            camera: hit.camera,
            node: hit.node,
            local: hit.local,
          },
        },
      })
      onDraft(null)
      if (shot) await keep(note.id, shot, false)
      if (close) await keep(note.id, close, true)
      onChanged()
    } catch (e) {
      failed(e)
      onChanged()
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("changeNotes.title")}</CardTitle>
        <CardDescription>
          {t("changeNotes.description", { asset })}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {notes.map((note) => (
          <NoteCard
            key={note.id}
            asset={asset}
            note={note}
            reply={replies[note.id]}
            setReplies={setReplies}
            send={send}
            busy={busy}
            onCompare={onCompare}
            renderAfter={renderAfter}
          />
        ))}
        <AssetChat
          asset={asset}
          ask={
            open.length
              ? request(
                  asset,
                  version,
                  open.map((n) => n.id)
                )
              : undefined
          }
        />
        {draft ? (
          <DraftForm
            draft={draft}
            onDraft={onDraft}
            addNote={addNote}
            busy={busy}
          />
        ) : (
          <Button
            size="sm"
            variant="outline"
            className="w-fit"
            onClick={() => onDraft({ text: "", point: null })}
          >
            <MapPinIcon data-icon="inline-start" /> {t("changeNotes.addNote")}
          </Button>
        )}
      </CardContent>
    </Card>
  )
}
