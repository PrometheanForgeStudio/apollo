"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { api, errorMessage, type Schemas } from "@workspace/api-client"
import { saveLastModel, useLastModel } from "@workspace/assistant/last-model"
import { args } from "@workspace/assistant/results"
import type { ModelRef, ProviderModels } from "@workspace/assistant/use-models"

export type Conversation = Schemas["AiConversationOut"]
export type ChatMessage = Schemas["ChatMessage"]
export type ChatPart = Schemas["ChatPart"]
export type PlanStep = Schemas["PlanStep"]
export type Answers = Schemas["QuestionAnswer"][]
export type Picture = Schemas["Picture"]
export type TextFile = Schemas["TextFile"]
export type Rating = ChatMessage["rating"]
export type Effort = NonNullable<Schemas["MessageIn"]["thinking"]>
/** What goes with a message. */
export type Extras = {
  effort?: Effort
  pictures?: Picture[]
  files?: TextFile[]
}

type StreamEvent =
  | { event: "text"; data: string }
  | { event: "thinking"; data: string }
  | { event: "plan"; data: PlanStep[] }
  | {
      event: "tool"
      data: {
        id: string
        name: string
        args: string
        /** Set for a call that can be drawn before it is done. */
        status?: "streaming"
      }
    }
  | {
      event: "tool_result"
      data: {
        id: string
        result: string
        status?: "done" | "error"
        sources?: ChatPart["sources"]
        pictures?: string[]
      }
    }
  | { event: "thought"; data: { seconds: number } }
  | { event: "tool_output"; data: { id: string; result: string } }
  | { event: "steps"; data: { task: string; steps: ChatPart["steps"] } }
  | { event: "permission"; data: ChatPart }
  | { event: "permission_done"; data: { id: string } }
  | { event: "error"; data: string }
  | { event: "done"; data: null }

/** Parses the reply's Server-Sent Events. */
async function* readEvents(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  for (;;) {
    const { value, done } = await reader.read()
    if (done) return
    const blocks = (buffer + decoder.decode(value, { stream: true })).split(
      "\n\n"
    )
    buffer = blocks.pop() ?? ""
    for (const block of blocks) {
      const [event, data] = block.split("\ndata: ")
      if (event && data !== undefined) {
        yield {
          event: event.replace("event: ", ""),
          data: JSON.parse(data),
        } as StreamEvent
      }
    }
  }
}

/** The reply's parts so far, with one more event applied. */
function apply(parts: ChatPart[], e: StreamEvent): ChatPart[] {
  const empty = {
    text: "",
    id: "",
    name: "",
    args: "",
    result: null,
    status: null,
    questions: null,
    sources: null,
    steps: null,
    url: "",
    seconds: null,
    agent: "",
  }
  if (e.event === "text" || e.event === "thinking") {
    const last = parts.at(-1)
    if (last?.type === e.event) {
      return [...parts.slice(0, -1), { ...last, text: last.text + e.data }]
    }
    return [...parts, { ...empty, type: e.event, text: e.data }]
  }
  if (e.event === "tool") {
    // Sent again when the agent says later what the call was given.
    if (parts.some((p) => p.id === e.data.id))
      return parts.map((p) => (p.id === e.data.id ? { ...p, ...e.data } : p))
    return [...parts, { ...empty, type: "tool", ...e.data }]
  }
  if (e.event === "permission") {
    // An agent can ask under an id its tool call doesn't have. A question takes the place
    // of the call that asked it.
    if (parts.some((p) => p.id === e.data.id))
      return e.data.questions
        ? parts.map((p) => (p.id === e.data.id ? e.data : p))
        : parts
    return [...parts, e.data]
  }
  if (e.event === "tool_result") {
    const { id, result, status = "done", sources = null, pictures } = e.data
    return parts.map((p) =>
      p.id === id ? { ...p, result, status, sources, pictures } : p
    )
  }
  if (e.event === "thought") {
    const last = parts.filter((p) => p.type === "thinking").at(-1)
    return parts.map((p) =>
      p === last ? { ...p, seconds: e.data.seconds } : p
    )
  }
  if (e.event === "tool_output") {
    return parts.map((p) =>
      p.id === e.data.id ? { ...p, result: e.data.result } : p
    )
  }
  if (e.event === "steps") {
    // The delegation is found by the task it was given.
    return parts.map((p) =>
      p.name === "delegate_task" && args(p.args).task === e.data.task
        ? { ...p, steps: e.data.steps }
        : p
    )
  }
  return parts
}

/** `busy`: a reply is already being written in that chat, so the message wasn't taken. */
export type Sent = "sent" | "busy" | "failed"

type Reply = {
  prompt: string | null
  pictures: Picture[]
  files: TextFile[]
  parts: ChatPart[]
  plan?: PlanStep[]
  /** Calls an external agent is waiting for permission to make. */
  asking: string[]
}

function answered(reply: Reply, id: string): Reply {
  return { ...reply, asking: reply.asking.filter((a) => a !== id) }
}

/** The admin's chats and the one that is open. */
export function useChat(providers: ProviderModels[] | null) {
  const { t } = useTranslation("assistant")
  const [chats, setChats] = React.useState<Conversation[] | null>(null)
  const [chatId, setChatId] = React.useState<string | null>(null)
  const [chat, setChat] = React.useState<Schemas["ChatOut"] | null>(null)
  /** The open chat's model, or the one picked for it. */
  const [model, setModel] = React.useState<ModelRef | null>(null)
  const [fallback, setFallback] = React.useState<ModelRef | null>(null)
  const last = useLastModel()
  // A new chat starts with the model picked last, unless its provider is gone.
  const current =
    model ??
    (providers?.some((p) => p.provider_id === last?.provider_id)
      ? last
      : fallback)
  const [reply, setReply] = React.useState<Reply | null>(null)
  const [errors, setErrors] = React.useState<string[]>([])
  /** The chat on screen, for answers that arrive after switching away. */
  const open = React.useRef<string | null>(null)

  const loadChats = React.useCallback(async () => {
    const { data, error } = await api.GET("/api/ai/conversations")
    if (data) setChats(data)
    else setErrors([errorMessage(error, t("loadFailed"))])
  }, [t])

  const loadChat = React.useCallback(
    async (id: string) => {
      const { data, error } = await api.GET(
        "/api/ai/conversations/{conversation_id}/chat",
        { params: { path: { conversation_id: id } } }
      )
      if (open.current !== id) return
      if (data) {
        setChat(data)
        setModel(data.model)
      } else setErrors([errorMessage(error, t("loadFailed"))])
    },
    [t]
  )

  React.useEffect(() => {
    void loadChats()
    void api.GET("/api/settings/ai").then(({ data }) => {
      setFallback(data?.default_model ?? null)
    })
  }, [loadChats])

  // A reply started before this page loaded: look again until it has finished.
  React.useEffect(() => {
    if (!chat?.running || reply || !chatId) return
    const timer = setTimeout(() => void loadChat(chatId), 2000)
    return () => clearTimeout(timer)
  }, [chat, reply, chatId, loadChat])

  function select(id: string | null) {
    open.current = id
    setChatId(id)
    setChat(null)
    setModel(null)
    setReply(null)
    setErrors([])
    if (id) void loadChat(id)
  }

  async function follow(
    id: string,
    prompt: string | null,
    request: Promise<{ response: Response; error?: unknown }>,
    { pictures = [], files = [] }: Extras = {},
    /** Told as soon as the server has taken the message, or not. */
    started: (sent: Sent) => void = () => {}
  ) {
    setReply({ prompt, pictures, files, parts: [], asking: [] })
    setErrors([])
    try {
      const { response, error } = await request
      if (!response.ok || !response.body) {
        // For a new message, 409 only means a reply is being written.
        const taken = prompt !== null && response.status === 409
        started(taken ? "busy" : "failed")
        if (!taken && open.current === id) {
          setErrors([errorMessage(error, t("sendFailed"))])
        }
      } else {
        started("sent")
        for await (const e of readEvents(response.body)) {
          if (open.current !== id) continue
          if (e.event === "error") setErrors((all) => [...all, e.data])
          else if (e.event === "plan") {
            setReply((now) => now && { ...now, plan: e.data })
          } else if (e.event === "permission_done") {
            setReply((now) => now && answered(now, e.data.id))
          } else {
            setReply(
              (now) =>
                now && {
                  ...now,
                  parts: apply(now.parts, e),
                  asking:
                    e.event === "permission"
                      ? [...now.asking, e.data.id]
                      : now.asking,
                }
            )
          }
        }
      }
    } catch {
      // No effect if the stream broke after the message was taken.
      started("failed")
      if (open.current === id) setErrors([t("sendFailed")])
    }
    if (open.current === id) {
      await loadChat(id)
      setReply(null)
    }
    void loadChats()
  }

  /** Unless it was "sent", the caller keeps the message. */
  async function send(
    text: string,
    { effort = "auto", pictures = [], files = [] }: Extras = {}
  ): Promise<Sent> {
    let id = chatId
    if (!id) {
      const { data, error } = await api.POST("/api/ai/conversations", {
        body: {
          title: "New chat",
          provider_id: current?.provider_id,
          model: current?.model,
        },
      })
      if (!data) {
        setErrors([errorMessage(error, t("sendFailed"))])
        return "failed"
      }
      id = data.id
      open.current = id
      setChatId(id)
    }
    const request = api.POST(
      "/api/ai/conversations/{conversation_id}/messages",
      {
        params: { path: { conversation_id: id } },
        body: {
          text,
          model: current,
          thinking: effort === "auto" ? null : effort,
          pictures,
          files,
        },
        parseAs: "stream",
      }
    )
    return new Promise((started) => {
      void follow(id, text, request, { pictures, files }, started)
    })
  }

  function decide(
    decisions: Record<string, boolean>,
    answers: Record<string, Answers | null>
  ) {
    if (!chatId) return
    void follow(
      chatId,
      null,
      api.POST("/api/ai/conversations/{conversation_id}/approvals", {
        params: { path: { conversation_id: chatId } },
        body: { decisions, answers },
        parseAs: "stream",
      })
    )
  }

  /** Answer a question of an external agent, or skip it with null. */
  async function answer(callId: string, answers: Answers | null) {
    await respond({ call_id: callId, approved: false, answers })
  }

  /** Answer an external agent, whose reply is waiting for it. */
  async function allow(callId: string, approved: boolean) {
    await respond({ call_id: callId, approved })
  }

  async function respond(body: Schemas["PermissionIn"]) {
    if (!chatId) return
    const { error } = await api.POST(
      "/api/ai/conversations/{conversation_id}/permissions",
      {
        params: { path: { conversation_id: chatId } },
        body,
      }
    )
    if (error) setErrors((all) => [...all, errorMessage(error)])
    else if (!reply) await loadChat(chatId)
  }

  function stop() {
    if (!chatId) return
    void api.POST("/api/ai/conversations/{conversation_id}/stop", {
      params: { path: { conversation_id: chatId } },
    })
  }

  /** Keeps the first `keep` messages of the admin's, with their replies. */
  async function restore(keep: number): Promise<boolean> {
    if (!chatId) return false
    const { error } = await api.POST(
      "/api/ai/conversations/{conversation_id}/restore",
      { params: { path: { conversation_id: chatId } }, body: { keep } }
    )
    if (error) setErrors([errorMessage(error)])
    await loadChat(chatId)
    return !error
  }

  async function rate(turn: number, rating: Rating) {
    if (!chatId) return
    const { error } = await api.POST(
      "/api/ai/conversations/{conversation_id}/feedback",
      {
        params: { path: { conversation_id: chatId } },
        body: { turn, rating: rating ?? null },
      }
    )
    if (error) setErrors([errorMessage(error)])
    await loadChat(chatId)
  }

  async function remove(id: string) {
    const { error } = await api.DELETE(
      "/api/ai/conversations/{conversation_id}",
      { params: { path: { conversation_id: id } } }
    )
    if (error) return setErrors([errorMessage(error)])
    if (open.current === id) select(null)
    void loadChats()
  }

  return {
    chats,
    chatId,
    chat,
    model: current,
    setModel(ref: ModelRef) {
      saveLastModel(ref)
      setModel(ref)
    },
    reply,
    errors,
    busy: reply !== null || !!chat?.running,
    /** A chat is open but not read yet, so whether it is busy isn't known. */
    loading: chatId !== null && chat === null,
    select,
    send,
    decide,
    allow,
    answer,
    stop,
    restore,
    rate,
    remove,
  }
}
