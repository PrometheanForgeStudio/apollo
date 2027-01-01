"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Spinner } from "@workspace/ui/components/spinner"

import type { Task } from "@/lib/studio/types"
import { failed } from "@workspace/studio-web/ui"
import { prepareTask } from "./start-task"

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
      const { chat, ask } = await prepareTask(t, task, brief, folder)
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
