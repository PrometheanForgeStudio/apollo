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
import type { Note } from "@/lib/studio/types"
import type { Hit } from "@workspace/viewer/glb-view"
import { AssetChat } from "@/components/studio/asset-chat"
import { failed } from "@workspace/studio-web/ui"
import { DraftForm } from "@/components/studio/notes/draft-form"
import { NoteCard } from "@/components/studio/notes/note-card"

/** A note being written. `point` is set by clicking the model. */
export type Draft = {
  text: string
  point: [number, number, number] | null
  /** The view the pin was placed from, as a PNG data URL, and a close-up of the pin. */
  shot?: string
  close?: string
  /** What the pin hit. */
  hit?: Hit
}

export function ChangeNotes({
  asset,
  version,
  notes,
  draft,
  onDraft,
  onChanged,
  onCompare,
}: {
  asset: string
  version: string
  notes: Note[]
  draft: Draft | null
  onDraft: (draft: Draft | null) => void
  onChanged: () => void
  /** Show a note's version beside the one made for it. */
  onCompare: (before: string, after: string) => void
}) {
  const { t } = useTranslation("studio")
  const [replies, setReplies] = React.useState<Record<string, string>>({})
  const [busy, setBusy] = React.useState(false)
  const open = notes.filter((n) => n.state === "open")
  const request = `Work on the open notes of asset ${asset} (version ${version}): ${open
    .map((n) => n.id)
    .join(
      ", "
    )}. Read them with list_notes and view_note, follow the change-asset skill, then answer each note with what you changed.`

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
          />
        ))}
        <AssetChat asset={asset} ask={open.length ? request : undefined} />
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
