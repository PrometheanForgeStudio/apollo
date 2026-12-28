"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { api } from "@workspace/api-client"
import { Button } from "@workspace/ui/components/button"
import { Spinner } from "@workspace/ui/components/spinner"

import { studio } from "@/lib/studio/api"
import type { CriterionCheck, Task } from "@/lib/studio/types"
import { failed } from "./common"

/** Opens the task's chat, on the task's own branch, with the work typed in but not sent. */
export function BuildButton({
  task,
  brief,
  folder,
}: {
  task: Task
  brief: string
  folder: string
}) {
  const { t } = useTranslation("studio")
  const [busy, setBusy] = React.useState(false)

  async function open() {
    setBusy(true)
    try {
      const build = await studio<{
        id: string
        branch: string
        conversation_id: string | null
        checks: CriterionCheck[]
      }>(`/overview/tasks/${task.id}/build`, { method: "POST" })
      let chat = build.conversation_id
      let ask = ""
      if (!chat) {
        const settings = await api.GET("/api/settings/ai")
        const model = settings.data?.default_model
        const made = await api.POST("/api/ai/conversations", {
          body: {
            title: task.title.slice(0, 100),
            provider_id: model?.provider_id,
            model: model?.model,
          },
        })
        if (!made.data) throw new Error(t("build.noChat"))
        chat = made.data.id
        await studio(`/builds/${build.id}/conversation`, {
          method: "PUT",
          body: { conversation_id: chat },
        })
        ask = [
          t("build.ask", { title: task.title, branch: build.branch }),
          task.detail ?? "",
          build.checks.length
            ? t("build.askCriteria", {
                build: build.id,
                criteria: build.checks
                  .map((c) => `- [${c.key}] ${c.criterion}`)
                  .join("\n"),
              })
            : "",
          brief.trim() ? t("build.askBrief", { brief: brief.trim() }) : "",
          ...(task.notes ?? []).map((note) =>
            t("play.noteAsk", {
              text: note.text,
              path: `${folder}/apollo/shots/${note.shot}`,
              x: Math.round(note.x * 100),
              y: Math.round(note.y * 100),
            })
          ),
        ]
          .filter(Boolean)
          .join("\n\n")
          .slice(0, 4000)
      }
      const query = new URLSearchParams({ chat, ...(ask ? { ask } : {}) })
      // A full load: the assistant reads the address as it starts.
      window.location.assign(`/assistant/?${query}`)
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  return (
    <Button size="sm" variant="outline" disabled={busy} onClick={open}>
      {busy ? <Spinner data-icon="inline-start" /> : null}
      {t(task.build ? "build.chat" : "build.start")}
    </Button>
  )
}
