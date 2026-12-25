"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { BellIcon, BellOffIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { toast } from "@workspace/ui/components/toast"

import { useAuth } from "@/components/auth-provider"
import { studio, useStudio } from "@/lib/studio/api"
import type { Gate, Projects, Run } from "@/lib/studio/types"
import { Choice, failed } from "./common"

/** Which game project the studio works on. Shown when there is more than one. */
export function ProjectSwitcher() {
  const { user } = useAuth()
  const { data } = useStudio<Projects>(user.is_admin ? "/projects" : null)
  if (!data || data.projects.length < 2) return null
  return (
    <div className="w-44">
      <Choice
        value={data.active}
        choices={data.projects.map((p) => ({ value: p.name, label: p.name }))}
        onChange={async (name) => {
          try {
            await studio(`/projects/${name}/activate`, { method: "POST" })
            // Every page shows the active project's files: start them again.
            window.location.assign("/")
          } catch (e) {
            failed(e)
          }
        }}
      />
    </div>
  )
}

const KEY = "apollo.notify"

/** Says when a run ends or a gate waits: a toast, and a desktop notification if turned on. */
export function Notifier() {
  const { user } = useAuth()
  const router = useRouter()
  const { data: runs } = useStudio<Run[]>(
    user.is_admin ? "/runs?limit=40" : null,
    5000
  )
  const { data: reviews } = useStudio<{ pending: Gate[] }>(
    user.is_admin ? "/reviews" : null,
    15000
  )
  const [enabled, setEnabled] = React.useState(false)
  const seenRuns = React.useRef<Map<string, string>>(null)
  const seenGates = React.useRef<Set<string>>(null)

  React.useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- only the browser knows
    setEnabled(
      localStorage.getItem(KEY) === "on" &&
        window.Notification?.permission === "granted"
    )
  }, [])

  const notify = React.useCallback(
    (title: string, body: string, href: string) => {
      toast.add({
        title,
        description: body,
        actionProps: { children: "Open", onClick: () => router.push(href) },
      })
      if (document.visibilityState !== "visible" && enabled) {
        const n = new Notification(title, { body, tag: href })
        n.onclick = () => {
          window.focus()
          router.push(href)
        }
      }
    },
    [enabled, router]
  )

  React.useEffect(() => {
    if (!runs) return
    const first = !seenRuns.current
    const seen = (seenRuns.current ??= new Map())
    for (const run of runs) {
      const before = seen.get(run.id)
      seen.set(run.id, run.status)
      if (first || before === run.status) continue
      if (
        (before === "running" || before === "queued") &&
        (run.status === "completed" || run.status === "failed")
      ) {
        notify(
          run.status === "completed" ? "Run finished" : "Run failed",
          run.title,
          `/runs/view/?id=${run.id}`
        )
      }
    }
  }, [runs, notify])

  React.useEffect(() => {
    if (!reviews) return
    const first = !seenGates.current
    const seen = (seenGates.current ??= new Set())
    for (const gate of reviews.pending) {
      const key = `${gate.asset}/${gate.version}/${gate.stage_id}`
      if (!first && !seen.has(key))
        notify(
          "Waiting on your decision",
          `${gate.asset_name}: ${gate.stage_id}`,
          "/reviews/"
        )
      seen.add(key)
    }
  }, [reviews, notify])

  if (!user.is_admin) return null
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      aria-pressed={enabled}
      title={
        enabled
          ? "Desktop notifications are on"
          : "Turn on desktop notifications"
      }
      onClick={async () => {
        const permission = enabled
          ? null
          : await window.Notification?.requestPermission()
        if (!enabled && permission !== "granted")
          return failed(
            new Error("This browser blocks notifications for this page")
          )
        localStorage.setItem(KEY, enabled ? "off" : "on")
        setEnabled(!enabled)
      }}
    >
      {enabled ? <BellIcon /> : <BellOffIcon />}
    </Button>
  )
}
