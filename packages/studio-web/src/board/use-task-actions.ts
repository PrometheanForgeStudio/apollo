import { useTranslation } from "react-i18next"

import { errorMessage } from "@workspace/api-client"
import { api } from "@workspace/assistant/api"
import { failed } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import type { Task } from "@workspace/studio-web/types/tasks"

export function useTaskActions(reload: () => void) {
  const { t } = useTranslation(["studioWeb", "common"])

  const change = async (path: string, method: string, body?: unknown) => {
    try {
      await studio(`/overview/tasks${path}`, { method, body })
      reload()
      return true
    } catch (e) {
      failed(e)
      return false
    }
  }

  const send = async (chat: string, text: string) => {
    const sent = await api.POST(
      "/api/ai/conversations/{conversation_id}/messages",
      { params: { path: { conversation_id: chat } }, body: { text } }
    )
    if (sent.error) throw new Error(errorMessage(sent.error, t("board.failed")))
  }

  const stop = async (task: Task) => {
    if (!task.agent) return
    const stopped = await api.POST(
      "/api/ai/conversations/{conversation_id}/stop",
      {
        params: { path: { conversation_id: task.agent.conversation_id } },
      }
    )
    if (stopped.error)
      failed(new Error(errorMessage(stopped.error, t("board.failed"))))
    reload()
  }

  return { change, send, stop }
}
