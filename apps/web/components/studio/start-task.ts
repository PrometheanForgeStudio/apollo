"use client"

import type { TFunction } from "i18next"

import { api } from "@workspace/api-client"

import { studio } from "@workspace/studio-web/api"
import type { CriterionCheck, Task } from "@/lib/studio/types"

type T = TFunction<"studio">

/**
 * The task's branch and the chat on it, made if need be, with what to ask the agent. `ask` is
 * empty when the chat was already there, unless `again`.
 */
export async function prepareTask(
  t: T,
  task: Task,
  brief: string,
  folder: string,
  again = false
) {
  const build = await studio<{
    id: string
    branch: string
    conversation_id: string | null
    checks: CriterionCheck[]
  }>(`/overview/tasks/${task.id}/build`, { method: "POST" })
  let chat = build.conversation_id
  let ask = ""
  const made = !chat
  if (!chat) {
    const settings = await api.GET("/api/settings/ai")
    const model = settings.data?.default_model
    const created = await api.POST("/api/ai/conversations", {
      body: {
        title: task.title.slice(0, 100),
        provider_id: model?.provider_id,
        model: model?.model,
      },
    })
    if (!created.data) throw new Error(t("build.noChat"))
    chat = created.data.id
    await studio(`/builds/${build.id}/conversation`, {
      method: "PUT",
      body: { conversation_id: chat },
    })
  }
  if (made || again) {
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
  return { build: build.id, chat, ask }
}
