"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Muted, done, failed } from "@workspace/studio-web/ui"
import { apiUrl, studio } from "@workspace/studio-web/api"
import type { Task } from "@/lib/studio/types"

type Pin = { x: number; y: number }

/** A picture of the running game: click a spot, say what is wrong. */
export function Shot({ name, build }: { name: string; build: string | null }) {
  const { t } = useTranslation("studio")
  const [pin, setPin] = React.useState<Pin | null>(null)
  const [text, setText] = React.useState("")
  const [saved, setSaved] = React.useState<{ href: string; label: string }>()
  return (
    <div className="grid gap-2">
      <button
        type="button"
        className="relative w-fit cursor-crosshair"
        aria-label={t("play.pin")}
        onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          // From the keyboard there is no spot: take the middle.
          setPin(
            e.detail
              ? {
                  x: (e.clientX - box.left) / box.width,
                  y: (e.clientY - box.top) / box.height,
                }
              : { x: 0.5, y: 0.5 }
          )
          setSaved(undefined)
        }}
      >
        {/* A file from the server: next/image does nothing for a static export. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={apiUrl(`/play/shots/${name}`)}
          alt={t("play.shot")}
          className="max-h-[60vh] max-w-full rounded-lg border"
        />
        {pin ? (
          <span
            className="absolute size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background bg-destructive"
            style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%` }}
          />
        ) : null}
      </button>
      {pin ? (
        <form
          className="flex gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            try {
              const made = await studio<{
                task: Task
                conversation_id: string | null
                path: string
              }>("/play/notes", {
                method: "POST",
                body: { shot: name, ...pin, text, build },
              })
              const ask = t("play.noteAsk", {
                text: text.trim(),
                path: made.path,
                x: Math.round(pin.x * 100),
                y: Math.round(pin.y * 100),
              })
              setSaved(
                made.conversation_id
                  ? {
                      href: `/assistant/?${new URLSearchParams({ chat: made.conversation_id, ask })}`,
                      label: t("play.tellAgent"),
                    }
                  : { href: "/", label: t("play.seeTasks") }
              )
              done(t("play.noted"))
              setText("")
              setPin(null)
            } catch (err) {
              failed(err)
            }
          }}
        >
          <Input
            autoFocus
            aria-label={t("play.note")}
            placeholder={t("play.note")}
            value={text}
            maxLength={2000}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" variant="outline" disabled={!text.trim()}>
            {t("play.save")}
          </Button>
        </form>
      ) : (
        <Muted>{t("play.pinHint")}</Muted>
      )}
      {saved ? (
        // A full load: the assistant reads the address as it starts.
        <a href={saved.href} className="text-sm underline">
          {saved.label}
        </a>
      ) : null}
    </div>
  )
}
