"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { useRouter } from "next/navigation"
import {
  BellIcon,
  BellOffIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { toast } from "@workspace/ui/components/toast"

import { isWatching, openChat } from "@workspace/assistant/chat-store"

import { ProjectSwitcher as StudioSwitcher } from "@workspace/studio-web/projects/project-switcher"
import { useAuth } from "@workspace/app-shell/auth-provider"
import { useStudio } from "@workspace/studio-web/api"
import { NOTIFY_KEY } from "@/lib/studio/notify"
import { onReply } from "@workspace/studio-web/live"
import type { Gate, Run } from "@/lib/studio/types"
import { failed } from "@workspace/studio-web/ui"
import { useProjectText } from "./project-text"

export function ProjectSwitcher() {
  return <StudioSwitcher describe={useProjectText().openDescription} />
}

const REPLY_TITLES = {
  replied: "header.replyFinished",
  failed: "header.replyFailed",
  waiting: "header.replyWaiting",
} as const

/** Says when a run or a chat reply ends, or a chat or gate waits: a toast, and a desktop notification if turned on. */
export function Notifier() {
  const { t } = useTranslation("studio")
  const { user } = useAuth()
  const router = useRouter()
  const { data: runs } = useStudio<Run[]>(
    user.is_admin ? "/runs?limit=40" : null,
    5000,
    true
  )
  const { data: reviews } = useStudio<{ pending: Gate[] }>(
    user.is_admin ? "/reviews" : null,
    15000,
    true
  )
  const [enabled, setEnabled] = React.useState(false)
  const seenRuns = React.useRef<Map<string, string>>(null)
  const seenGates = React.useRef<Set<string>>(null)

  React.useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- only the browser knows
    setEnabled(
      localStorage.getItem(NOTIFY_KEY) === "on" &&
        window.Notification?.permission === "granted"
    )
  }, [])

  const notify = React.useCallback(
    (title: string, body: string, href: string, opened?: () => void) => {
      const go = () => {
        opened?.()
        router.push(href)
      }
      toast.add({
        title,
        description: body,
        actionProps: {
          children: t("header.openAction"),
          onClick: go,
        },
      })
      if (document.visibilityState !== "visible" && enabled) {
        const n = new Notification(title, { body, tag: href })
        n.onclick = () => {
          window.focus()
          go()
        }
      }
    },
    [enabled, router, t]
  )

  React.useEffect(
    () =>
      onReply(({ conversation, title, kind }) => {
        if (isWatching(conversation)) return
        notify(
          t(REPLY_TITLES[kind]),
          title,
          `/assistant/?chat=${conversation}`,
          () => openChat(conversation)
        )
      }),
    [notify, t]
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
          t(
            run.status === "completed"
              ? "header.runFinished"
              : "header.runFailed"
          ),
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
          t("header.waiting"),
          `${gate.asset_name}: ${gate.stage_id}`,
          "/reviews/"
        )
      seen.add(key)
    }
  }, [reviews, notify, t])

  if (!user.is_admin) return null
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      aria-pressed={enabled}
      title={enabled ? t("header.notificationsOn") : t("header.turnOn")}
      onClick={async () => {
        const permission = enabled
          ? null
          : await window.Notification?.requestPermission()
        if (!enabled && permission !== "granted")
          return failed(new Error(t("header.blocked")))
        localStorage.setItem(NOTIFY_KEY, enabled ? "off" : "on")
        setEnabled(!enabled)
      }}
    >
      {enabled ? <BellIcon /> : <BellOffIcon />}
    </Button>
  )
}
