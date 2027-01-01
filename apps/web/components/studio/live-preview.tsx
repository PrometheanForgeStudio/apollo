"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { EyeIcon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { apiUrl, useStudio } from "@workspace/studio-web/api"
import { AssetFiles, type Listed } from "@workspace/studio-web/files/version-files"

// Docked beside the page, so it stays in sight next to the chat while an agent works. The
// header button and the panel share whether it is open, remembered in this browser.
const KEY = "apollo.preview"
const listeners = new Set<() => void>()

const isOpen = () => localStorage.getItem(KEY) === "open"

function setOpen(open: boolean) {
  localStorage.setItem(KEY, open ? "open" : "closed")
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

function useOpen() {
  const { user } = useAuth()
  const shown = React.useSyncExternalStore(subscribe, isOpen, () => false)
  return { available: user.is_admin, open: user.is_admin && shown }
}

export function PreviewToggle() {
  const { t } = useTranslation("studio")
  const { available, open } = useOpen()
  if (!available) return null
  const label = t(open ? "livePreview.close" : "livePreview.open")
  return (
    <Button
      variant={open ? "secondary" : "ghost"}
      size="icon-sm"
      aria-label={label}
      aria-expanded={open}
      title={label}
      onClick={() => setOpen(!open)}
    >
      <EyeIcon />
    </Button>
  )
}

/** The newest build picture, fetched again while this is on screen. */
function useViewport() {
  const [image, setImage] = React.useState<string>()
  const [state, setState] = React.useState<"looking" | "open" | "closed">(
    "looking"
  )
  // null: the server was not reached.
  const [problem, setProblem] = React.useState<string | null>()
  React.useEffect(() => {
    let stopped = false
    let shown: string | undefined
    let timer: ReturnType<typeof setTimeout>
    async function take() {
      let wait = 3000
      if (document.visibilityState === "visible") {
        try {
          const res = await fetch(apiUrl("/preview/blender"))
          if (stopped) return
          if (res.ok) {
            const blob = await res.blob()
            if (stopped) return
            if (shown) URL.revokeObjectURL(shown)
            shown = URL.createObjectURL(blob)
            setImage(shown)
            setState("open")
            setProblem(undefined)
            wait = 1500
          } else if (res.status === 404) {
            setImage(undefined)
            setState("closed")
          } else {
            // The last picture stays.
            const body = (await res.json().catch(() => null)) as {
              detail?: string
            } | null
            setState("open")
            setProblem(body?.detail ?? res.statusText)
          }
        } catch {
          setProblem(null)
        }
      }
      if (!stopped) timer = setTimeout(take, wait)
    }
    void take()
    return () => {
      stopped = true
      clearTimeout(timer)
      if (shown) URL.revokeObjectURL(shown)
    }
  }, [])
  return { image, state, problem }
}

function AssetPreview() {
  const { data, error } = useStudio<Listed>("/preview/latest", 5000)
  if (error) return <p className="text-sm text-destructive">{error}</p>
  return data ? <AssetFiles key={data.asset} listed={data} /> : null
}

function Preview() {
  const { t } = useTranslation("studio")
  const viewport = useViewport()
  const [chosen, setChosen] = React.useState<"blender" | "asset">()
  // Blender while a build is recent, until the person picks.
  const tab = chosen ?? (viewport.state === "open" ? "blender" : "asset")
  return (
    <>
      <div className="flex gap-1">
        {(["blender", "asset"] as const).map((id) => (
          <Button
            key={id}
            size="sm"
            variant={tab === id ? "secondary" : "ghost"}
            aria-pressed={tab === id}
            onClick={() => setChosen(id)}
          >
            {id === "blender" ? "Blender" : t("livePreview.asset")}
          </Button>
        ))}
      </div>
      {tab === "asset" ? (
        <AssetPreview />
      ) : viewport.state === "closed" ? (
        <p className="text-sm text-muted-foreground">
          {t("livePreview.closed")}
        </p>
      ) : (
        <>
          {viewport.image ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={viewport.image}
              alt={t("livePreview.view")}
              className="w-full rounded-lg"
            />
          ) : null}
          {viewport.problem !== undefined && viewport.problem !== "" ? (
            <p className="text-xs text-muted-foreground">
              {viewport.problem ?? t("livePreview.unreachable")}
            </p>
          ) : null}
        </>
      )}
    </>
  )
}

export function PreviewPanel() {
  const { t } = useTranslation("studio")
  const { open } = useOpen()
  if (!open) return null
  return (
    <aside
      aria-label={t("livePreview.title")}
      className="fixed inset-0 z-40 flex flex-col gap-3 overflow-y-auto bg-background p-3 lg:sticky lg:top-2 lg:z-auto lg:my-2 lg:mr-2 lg:h-[calc(100svh-1rem)] lg:w-80 lg:shrink-0 lg:rounded-xl lg:shadow-sm xl:w-96"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium">{t("livePreview.title")}</h2>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={t("livePreview.close")}
          onClick={() => setOpen(false)}
        >
          <XIcon />
        </Button>
      </div>
      <Preview />
    </aside>
  )
}
