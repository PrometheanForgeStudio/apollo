"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  ChartColumnIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  Minimize2Icon,
  PanelRightIcon,
  XIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"

import { AgentUI, surfaceTitle } from "@workspace/assistant/agent-ui"
import type { AssistantExtension } from "@workspace/assistant/extension"
import type { Surface } from "@workspace/assistant/surfaces"

// Room for the list of chats, the chat and the canvas side by side.
const WIDE = "(min-width: 80rem)"
const CLOSED = "assistant.canvas.closed"

function watchWidth(changed: () => void) {
  const query = window.matchMedia(WIDE)
  query.addEventListener("change", changed)
  return () => query.removeEventListener("change", changed)
}

/** Which interface the canvas shows, and whether it is there at all. It follows the newest
 * one; an earlier one picked stays until the agent draws again. */
export function useCanvas(surfaces: Surface[], allowed: boolean) {
  const wide = React.useSyncExternalStore(
    watchWidth,
    () => window.matchMedia(WIDE).matches,
    () => false
  )
  const [closed, setClosed] = React.useState(
    () => typeof window !== "undefined" && !!localStorage.getItem(CLOSED)
  )
  const [picked, setPicked] = React.useState({ id: "", of: 0 })
  const found =
    picked.of === surfaces.length
      ? surfaces.findIndex((s) => s.id === picked.id)
      : -1
  const at = found < 0 ? surfaces.length - 1 : found
  const available = allowed && wide

  function close(now: boolean) {
    setClosed(now)
    if (now) localStorage.setItem(CLOSED, "1")
    else localStorage.removeItem(CLOSED)
  }

  return {
    /** The screen has room for one. */
    available,
    open: available && !closed && surfaces.length > 0,
    at,
    surfaces,
    pick: (id: string) => {
      setPicked({ id, of: surfaces.length })
      close(false)
    },
    close: () => close(true),
  }
}

export type CanvasState = ReturnType<typeof useCanvas>

/** Stands in the thread for an interface that is on the canvas, or could be. */
export function CanvasLink({
  surface,
  canvas,
}: {
  surface: Surface
  canvas: CanvasState
}) {
  const { t } = useTranslation("assistant")
  return (
    <Button
      variant="outline"
      size="sm"
      className="max-w-full self-start"
      aria-pressed={
        canvas.open && canvas.surfaces[canvas.at]?.id === surface.id
      }
      onClick={() => canvas.pick(surface.id)}
    >
      <PanelRightIcon data-icon="inline-start" />
      <span className="truncate">
        {canvas.open
          ? surfaceTitle(surface.call) || t("canvas.title")
          : t("canvas.show")}
      </span>
    </Button>
  )
}

/** The newest interface, kept beside the chat while it is talked about. */
export function Canvas({
  canvas,
  busy,
  onSend,
  renderFile,
}: {
  canvas: CanvasState
  busy: boolean
  onSend: (message: string) => void
  renderFile?: AssistantExtension["renderFile"]
}) {
  const { t } = useTranslation("assistant")
  const { surfaces, at } = canvas
  const surface = surfaces[at]!
  // An earlier one is there to look at: what it asks has been answered or replaced.
  const old = at < surfaces.length - 1
  const step = (by: number) => canvas.pick(surfaces[at + by]!.id)
  return (
    <aside
      aria-label={t("canvas.title")}
      className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-xl border"
    >
      <header className="flex items-center gap-1 border-b py-1 pr-1 pl-3">
        <h2 className="min-w-0 flex-1 truncate text-sm font-medium">
          {t("canvas.title")}
        </h2>
        {surfaces.length > 1 && (
          <>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t("canvas.previous")}
              disabled={at === 0}
              onClick={() => step(-1)}
            >
              <ChevronLeftIcon />
            </Button>
            <span className="text-xs text-muted-foreground tabular-nums">
              {t("canvas.place", { at: at + 1, count: surfaces.length })}
            </span>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t("canvas.next")}
              disabled={!old}
              onClick={() => step(1)}
            >
              <ChevronRightIcon />
            </Button>
          </>
        )}
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={t("canvas.close")}
          onClick={canvas.close}
        >
          <XIcon />
        </Button>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <AgentUI
          // A change keeps it in place, with what was typed into it.
          key={surface.root}
          call={surface.call}
          disabled={busy || old}
          onSend={onSend}
          renderFile={renderFile}
        />
      </div>
      <footer className="flex flex-wrap justify-end gap-1 border-t p-1">
        {(
          [
            ["shorter", Minimize2Icon],
            ["chart", ChartColumnIcon],
          ] as const
        ).map(([what, Icon]) => (
          <Button
            key={what}
            variant="ghost"
            size="sm"
            disabled={busy || old}
            onClick={() => onSend(t(`canvas.${what}Ask`))}
          >
            <Icon data-icon="inline-start" />
            {t(`canvas.${what}`)}
          </Button>
        ))}
      </footer>
    </aside>
  )
}
