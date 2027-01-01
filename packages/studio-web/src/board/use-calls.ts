import * as React from "react"

import { api } from "@workspace/assistant/api"

/** The agent's last tool calls in the task's chat, kept up to date while it works. */
export function useCalls(chat: string | undefined, live: boolean) {
  const [calls, setCalls] = React.useState<
    { id: string; name: string; status: string }[]
  >([])
  React.useEffect(() => {
    if (!chat) return
    let cancelled = false
    const load = async () => {
      const { data } = await api.GET(
        "/api/ai/conversations/{conversation_id}/chat",
        { params: { path: { conversation_id: chat } } }
      )
      if (cancelled || !data) return
      setCalls(
        data.messages
          .flatMap((m) => m.parts)
          .flatMap((p) =>
            p.type === "tool"
              ? [{ id: p.id, name: p.name, status: p.status ?? "" }]
              : []
          )
          .slice(-12)
      )
    }
    void load()
    const timer = live ? setInterval(load, 3000) : undefined
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [chat, live])
  return calls
}
