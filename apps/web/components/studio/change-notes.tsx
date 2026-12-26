"use client"

import * as React from "react"
import Link from "next/link"
import { MapPinIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Textarea } from "@workspace/ui/components/textarea"

import { apiUrl, studio, useStudio, versionUrl } from "@/lib/studio/api"
import type { Note, NoteState, VersionRecord } from "@/lib/studio/types"
import type { Hit } from "./glb-view"
import { Muted, failed } from "./common"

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

const STATES: Record<NoteState, string> = {
  open: "Open",
  waiting: "Waiting for approval",
  changed: "Changed, to check",
  done: "Done",
  declined: "Dropped",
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
        <CardTitle>Changes to make</CardTitle>
        <CardDescription>
          Write what is wrong, then ask the assistant to change {asset}. You
          read its script before it runs, and the result is a new version.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {notes.map((note) => (
          <div
            key={note.id}
            id={`note-${note.id}`}
            className="grid gap-1.5 rounded-lg border p-2"
          >
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
              <span className="font-mono">{note.id}</span>
              <Badge variant={note.state === "open" ? "default" : "secondary"}>
                {STATES[note.state]}
              </Badge>
              <span>
                on {note.version}
                {note.changed_in ? `, changed in ${note.changed_in}` : ""}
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
                      href={apiUrl(
                        `/assets/${asset}/notes/${note.id}/shot${query}`
                      )}
                      target="_blank"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={apiUrl(
                          `/assets/${asset}/notes/${note.id}/shot${query}`
                        )}
                        alt={
                          query
                            ? `Close-up of ${note.id}`
                            : `The view ${note.id} was written from`
                        }
                        className="checker max-h-24 rounded-md"
                      />
                    </a>
                  )
                )}
              </div>
            ) : null}
            {note.changed_in && note.state !== "waiting" && note.camera ? (
              <AfterShot asset={asset} note={note} version={note.changed_in} />
            ) : null}
            {note.replies.map((reply, i) => (
              <p
                key={i}
                className="border-l-2 pl-2 text-sm whitespace-pre-wrap"
              >
                <span className="text-muted-foreground">{reply.by}: </span>
                {reply.text}
              </p>
            ))}
            <form
              onSubmit={async (e) => {
                e.preventDefault()
                const text = replies[note.id]?.trim()
                if (text && (await send(`/${note.id}/reply`, "POST", { text })))
                  setReplies((all) => ({ ...all, [note.id]: "" }))
              }}
            >
              <Input
                value={replies[note.id] ?? ""}
                onChange={(e) =>
                  setReplies((all) => ({ ...all, [note.id]: e.target.value }))
                }
                placeholder="Reply…"
                aria-label={`Reply to ${note.id}`}
              />
            </form>
            <div className="flex flex-wrap gap-1">
              {note.changed_in ? (
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => onCompare(note.version, note.changed_in!)}
                >
                  Before and after
                </Button>
              ) : null}
              {(note.status === "open"
                ? ([
                    ["done", "Done"],
                    ["declined", "Drop"],
                  ] as const)
                : ([["open", "Reopen"]] as const)
              ).map(([status, label]) => (
                <Button
                  key={status}
                  size="xs"
                  variant="ghost"
                  disabled={busy}
                  onClick={() => send(`/${note.id}`, "PUT", { status })}
                >
                  {label}
                </Button>
              ))}
            </div>
          </div>
        ))}
        {open.length ? (
          <Button
            size="sm"
            className="w-fit"
            nativeButton={false}
            render={
              <Link href={`/assistant/?ask=${encodeURIComponent(request)}`} />
            }
          >
            Work on {open.length === 1 ? "this note" : "these notes"} with the
            assistant
          </Button>
        ) : null}
        {draft ? (
          <form
            className="grid gap-2"
            onSubmit={async (e) => {
              e.preventDefault()
              await addNote(draft)
            }}
          >
            <Textarea
              autoFocus
              value={draft.text}
              onChange={(e) => onDraft({ ...draft, text: e.target.value })}
              placeholder="What should change?"
              aria-label="What should change"
            />
            <Muted>
              {draft.point
                ? "Pinned. Click the model again to move the pin."
                : "Click the model to pin the spot, if the note is about one."}
            </Muted>
            <div className="flex gap-2">
              <Button
                type="submit"
                size="sm"
                disabled={busy || !draft.text.trim()}
              >
                Add the note
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => onDraft(null)}
              >
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <Button
            size="sm"
            variant="outline"
            className="w-fit"
            onClick={() => onDraft({ text: "", point: null })}
          >
            <MapPinIcon data-icon="inline-start" /> Add a note
          </Button>
        )}
      </CardContent>
    </Card>
  )
}

/** The version made for a note, seen from where the note was written. */
function AfterShot({
  asset,
  note,
  version,
}: {
  asset: string
  note: Note
  version: string
}) {
  const { data } = useStudio<VersionRecord>(
    `/assets/${asset}/versions/${version}`
  )
  const main = data?.main_artifact
    ? data.artifacts[data.main_artifact]
    : undefined
  const url =
    main?.kind === "mesh.glb"
      ? versionUrl(asset, version, main.path)
      : undefined
  const [image, setImage] = React.useState<string>()
  const [asked, setAsked] = React.useState(false)
  React.useEffect(() => {
    if (!asked || !url) return
    let cancelled = false
    void import("@/lib/studio/three-view")
      .then((m) => m.renderShot(url, note.camera, note.point))
      .then((shot) => !cancelled && setImage(shot))
      .catch(() => !cancelled && setImage(""))
    return () => {
      cancelled = true
    }
    // The note's camera and point never change once written.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asked, url])
  if (!url) return null
  return image ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={image}
      alt={`${version} seen from where ${note.id} was written`}
      className="max-h-32 w-fit rounded-md"
    />
  ) : (
    <Button
      size="xs"
      variant="outline"
      className="w-fit"
      disabled={asked && image === undefined}
      onClick={() => {
        setImage(undefined)
        setAsked(true)
      }}
    >
      {asked && image === undefined ? "Drawing…" : `Show ${version} from there`}
    </Button>
  )
}

/** The script a change is about to run, shown where it is approved. */
export function ChangeScript({
  asset,
  version,
  path,
  textures,
}: {
  asset: string
  version: string
  path: string
  /** Poly Haven "id:1k,…" the run downloads once approved. */
  textures: string
}) {
  const [script, setScript] = React.useState<string>()
  React.useEffect(() => {
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.statusText))))
      .then((text) => !cancelled && setScript(text))
      .catch(() => !cancelled && setScript(undefined))
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  return (
    <div className="grid min-w-0 gap-1.5">
      <p className="text-sm text-destructive">
        Read it first: Blender runs this on this computer with the rights of the
        account Apollo runs under. Nothing contains it.
      </p>
      {textures ? (
        <p className="text-sm">
          Approving also downloads from Poly Haven (CC0):{" "}
          <span className="font-mono">{textures}</span>
        </p>
      ) : null}
      <pre className="max-h-96 overflow-auto rounded-lg bg-muted/40 p-2 text-xs">
        {script ?? "Loading the script…"}
      </pre>
    </div>
  )
}
