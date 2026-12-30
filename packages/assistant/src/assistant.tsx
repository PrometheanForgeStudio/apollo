"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BotIcon,
  LoaderCircleIcon,
  PlusIcon,
  TriangleAlertIcon,
  XIcon,
} from "lucide-react"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@workspace/ui/components/alert-dialog"
import { Alert, AlertDescription } from "@workspace/ui/components/alert"
import { Button } from "@workspace/ui/components/button"
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@workspace/ui/components/empty"
import { MessageScrollerItem } from "@workspace/ui/components/message-scroller"
import {
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"
import { cn } from "@workspace/ui/lib/utils"

import { dataUrl, extras, type Attached } from "@workspace/chat/attachments"
import {
  recall,
  remember,
  watching,
} from "@workspace/assistant/chat-store"
import { ChatHeader } from "@workspace/assistant/chat-header"
import {
  ChatMessageView,
  type MessageActions,
} from "@workspace/assistant/chat-message"
import { Chat as Thread } from "@workspace/chat/elements/chat"
import { Checkpoint } from "@workspace/chat/elements/checkpoint"
import { Context } from "@workspace/chat/elements/context"
import {
  EffortSelector,
  ModelSelector,
} from "@workspace/chat/elements/model-selector"
import { Plan } from "@workspace/chat/elements/plan"
import { PromptInput } from "@workspace/chat/elements/prompt-input"
import { Suggestions } from "@workspace/chat/elements/suggestion"
import {
  attachedTo,
  blocks,
  EMPTY_PART,
  textOf,
} from "@workspace/assistant/message-parts"
import { Canvas, useCanvas } from "@workspace/assistant/canvas"
import { isSurface, surfacesOf } from "@workspace/assistant/surfaces"
import { MessageQueue } from "@workspace/assistant/message-queue"
import {
  useChat,
  type Answers,
  type ChatMessage,
  type Conversation,
  type Effort,
} from "@workspace/assistant/use-chat"
import { useModels } from "@workspace/assistant/use-models"
import type {
  AssistantExtension,
  ChatContext,
} from "@workspace/assistant/extension"
import { mentioned } from "@workspace/chat/mentions"

/** Set when the chat is in the side panel, not on its own page. */
export type Panel = { open: boolean; onClose: () => void }

type Queued = {
  chat: string
  text: string
  effort: Effort
  pictures: Attached[]
}

const useNoSuggestions = (): string[] => []
const useNoContext = (): ChatContext => ({ references: [] })

/** The whole chat. The server lets only admins use it: the app decides who sees it. */
export function Assistant({
  panel,
  extension = {},
}: {
  panel?: Panel
  extension?: AssistantExtension
}) {
  const { t } = useTranslation("assistant")
  const { t: tc } = useTranslation("common")
  const { providers, reload } = useModels()
  const state = useChat(providers)
  const { chats, chatId, chat, reply, errors, busy, loading } = state
  const useSuggestions = extension.useSuggestions ?? useNoSuggestions
  const suggestions = useSuggestions().map((message) => ({
    label: message,
    message,
  }))
  const useChatContext = extension.useChatContext ?? useNoContext
  const context = useChatContext()
  const [withCurrent, setWithCurrent] = React.useState(() =>
    recall("page-context", true)
  )
  function includeCurrent(next: boolean) {
    remember("page-context", next)
    setWithCurrent(next)
  }
  // The Assistant page has nothing else on screen to talk about.
  const current = panel ? context.current : undefined
  const [text, setText] = React.useState("")
  // A page can hand over what to ask (`?ask=`); the person still reads it and sends it.
  // And which chat to ask it in (`?chat=`). Read in an effect: after a client-side
  // navigation the address is not the new one yet while this first renders.
  const select = React.useRef(state.select)
  const inPanel = !!panel
  React.useEffect(() => {
    if (inPanel) return
    const query = new URLSearchParams(window.location.search)
    const ask = query.get("ask")
    if (ask) setText(ask.slice(0, 4000))
    const id = query.get("chat")
    if (id) select.current(id)
  }, [inPanel])
  // Approve or deny for a tool, answers (or null, skipped) for a question.
  const [choices, setChoices] = React.useState<
    Record<string, boolean | Answers | null>
  >({})
  const [effort, setEffort] = React.useState<Effort>("auto")
  const [pictures, setPictures] = React.useState<Attached[]>([])
  const [queue, setQueued] = React.useState(() =>
    recall<Queued[]>("queue", [])
  )
  const [paused, setStopped] = React.useState(() => recall("paused", false))
  // Written to the store at once: a send can fail after the chat has left the screen.
  const setQueue = React.useCallback(
    (change: (all: Queued[]) => Queued[]) => {
      const next = change(recall<Queued[]>("queue", []))
      remember("queue", next)
      setQueued(next)
    },
    []
  )
  function setPaused(next: boolean) {
    remember("paused", next)
    setStopped(next)
  }
  // Asked before messages are dropped.
  const [dropping, setDropping] = React.useState<(() => void) | null>(null)
  const [removing, setRemoving] = React.useState<Conversation | null>(null)
  // Kept apart, so the dialog still names the chat while it closes.
  const [confirming, setConfirming] = React.useState(false)
  const input = React.useRef<HTMLTextAreaElement>(null)
  const shown = panel?.open
  const visible = !panel || panel.open
  React.useEffect(() => {
    watching(visible ? chatId : null)
    return () => watching(null)
  }, [visible, chatId])

  const messages: ChatMessage[] = [...(chat?.messages ?? [])]
  if (reply?.prompt) {
    messages.push({
      role: "user",
      parts: [
        { ...EMPTY_PART, type: "text", text: reply.prompt },
        ...reply.files.map((f) => ({
          ...EMPTY_PART,
          type: "file" as const,
          ...f,
        })),
        ...reply.pictures.map((p) => ({
          ...EMPTY_PART,
          type: "file" as const,
          url: dataUrl(p),
        })),
      ],
    })
  }
  // Without the reply's stream (the page was reloaded), only what is waiting.
  const parts = reply ? reply.parts : (chat?.asking ?? [])
  if (parts.length) {
    messages.push({ role: "assistant", parts })
  }
  const asking = reply ? reply.asking : (chat?.asking.map((p) => p.id) ?? [])
  const pending = busy
    ? []
    : messages
        .flatMap((m) => m.parts)
        .filter((p) => p.type === "tool" && p.status === "pending")
  const waiting = pending.map((p) => p.id)
  const plan = reply?.plan ?? chat?.plan ?? []
  const drawn = surfacesOf(messages.flatMap((m) => m.parts))
  // The side panel is too narrow for one.
  const canvas = useCanvas(
    [...drawn.values()].filter((s) => isSurface(s.call)),
    !panel
  )

  // The panel stays loaded while closed: providers may have changed since.
  React.useEffect(() => {
    if (!shown) return
    input.current?.focus()
    void reload()
  }, [shown, reload])

  function askToRemove(conversation: Conversation) {
    setRemoving(conversation)
    setConfirming(true)
  }

  function decide(id: string, choice: boolean | Answers | null) {
    const next = { ...choices, [id]: choice }
    // The reply goes on once every waiting call has an answer.
    if (waiting.every((call) => call in next)) {
      setChoices({})
      const decisions: Record<string, boolean> = {}
      const answers: Record<string, Answers | null> = {}
      for (const call of waiting) {
        const value = next[call]!
        if (typeof value === "boolean") decisions[call] = value
        else answers[call] = value
      }
      state.decide(decisions, answers)
    } else setChoices(next)
  }

  // While a reply is going or waits for an answer, what is written waits its turn.
  const blocked = busy || waiting.length > 0
  const queued = queue.filter((q) => q.chat === chatId)

  async function submit(message = text.trim(), fromBox = true) {
    if (!message) return
    const typed = fromBox ? pictures : []
    if (fromBox) {
      setText("")
      setPictures([])
    }
    // Taken now, so a queued message is about what was on screen when it was written.
    let sent: Attached[]
    try {
      sent = [
        ...typed,
        ...(current && withCurrent ? [await current.attach()] : []),
        ...mentioned(message, context.references),
      ]
    } catch {
      if (fromBox) {
        setText((now) => now || message)
        setPictures((now) => (now.length ? now : typed))
      }
      return
    }
    const item = { chat: chatId ?? "", text: message, effort, pictures: sent }
    if ((blocked || loading) && chatId) {
      setQueue((all) => [...all, item])
      return
    }
    setPaused(false)
    const result = await state.send(message, { effort, ...extras(sent) })
    if (result === "busy") setQueue((all) => [item, ...all])
    else if (result === "failed" && fromBox) {
      // Unless something new has been written since.
      setText((now) => now || message)
      setPictures((now) => (now.length ? now : typed))
    }
  }

  /** Sends a queued message, which goes back to the front if it isn't taken. */
  async function sendQueued(next: Queued) {
    setQueue((all) => all.filter((q) => q !== next))
    const result = await state.send(next.text, {
      effort: next.effort,
      ...extras(next.pictures),
    })
    if (result !== "sent") setQueue((all) => [next, ...all])
  }

  const sendNext = React.useEffectEvent(() => {
    const next = queued[0]
    if (next) void sendQueued(next)
  })
  const ready =
    !blocked && !paused && !errors.length && !!chat && queued.length > 0
  React.useEffect(() => {
    if (ready) sendNext()
  }, [ready])

  /** Drops the message numbered `turn` and all after it; asks if more than one goes. */
  function drop(turn: number, then?: () => void, ask = false) {
    const go = () =>
      void state.restore(turn).then((ok) => {
        if (ok) then?.()
      })
    const turns = messages.filter((m) => m.role === "user").length
    if (ask || turn < turns - 1) setDropping(() => go)
    else go()
  }

  const waits = (id: string) => waiting.includes(id) || asking.includes(id)
  // A chain that is running already says the reply is going.
  const last = messages.at(-1)
  const tail =
    last?.role === "assistant" ? blocks(last.parts, waits).at(-1) : undefined
  const working = !!tail && "steps" in tail

  const actions: MessageActions = {
    waits,
    choice: (id) => choices[id],
    onDecide: (id, approved) =>
      asking.includes(id)
        ? void state.allow(id, approved)
        : decide(id, approved),
    onAnswer: (id, answers) =>
      asking.includes(id)
        ? void state.answer(id, answers)
        : decide(id, answers),
    onSend: (message) => void submit(message, false),
    extension,
    canvas,
    drawn,
  }

  return (
    <div
      className={cn(
        "flex flex-col",
        panel
          ? "h-full gap-3"
          : "h-[calc(100svh-var(--header-height)-4rem)] min-h-80 gap-4 lg:flex-row"
      )}
    >
      <ChatHeader
        chats={chats}
        chatId={chatId}
        onSelect={state.select}
        onRemove={askToRemove}
        onClose={panel?.onClose}
      />

      <section
        className={cn(
          "mx-auto flex min-h-0 w-full flex-col gap-3",
          canvas.open ? "w-96 flex-none 2xl:w-[32rem]" : "max-w-5xl flex-1"
        )}
      >
        <div className="min-h-0 flex-1">
          {!messages.length && !chatId ? (
            <Empty className="h-full">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <BotIcon />
                </EmptyMedia>
                <EmptyTitle>{t("title")}</EmptyTitle>
                <EmptyDescription>{t("empty")}</EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : (
            // A new scroller for each chat, so it starts at that chat's end.
            <Thread key={chatId} busy={busy}>
              {messages.map((message, i) => {
                const mine = message.role === "user"
                // Which of the admin's messages this is, or replies to.
                const turn =
                  messages.slice(0, i + 1).filter((m) => m.role === "user")
                    .length - 1
                const live = busy && i === messages.length - 1
                const asked = messages
                  .slice(0, i)
                  .filter((m) => m.role === "user")
                  .at(-1)
                // The reply can be judged and asked again once it has ended.
                const ended = !mine && !busy && !waiting.length
                return (
                  <MessageScrollerItem
                    key={i}
                    messageId={String(i)}
                    scrollAnchor={mine}
                    // The message just sent slides up into its place.
                    className={
                      mine && busy && i >= messages.length - 2
                        ? "animate-in duration-300 fade-in slide-in-from-bottom-4 motion-reduce:animate-none"
                        : undefined
                    }
                  >
                    <ChatMessageView
                      message={message}
                      live={live}
                      latest={i === messages.length - 1}
                      busy={busy}
                      actions={actions}
                      onEdit={
                        mine && !busy && turn >= 0
                          ? () =>
                              drop(turn, () => {
                                setText(textOf(message))
                                // Context is taken again when it is sent.
                                setPictures(
                                  attachedTo(message).filter(
                                    (a) => !a.name.startsWith("@")
                                  )
                                )
                                input.current?.focus()
                              })
                          : undefined
                      }
                      onRetry={
                        ended && asked
                          ? () =>
                              drop(
                                turn,
                                () =>
                                  void state.send(textOf(asked), {
                                    effort,
                                    ...extras(attachedTo(asked)),
                                  })
                              )
                          : undefined
                      }
                      onRate={
                        ended && turn >= 0
                          ? (rating) => void state.rate(turn, rating)
                          : undefined
                      }
                    />
                    {!mine && !busy && i < messages.length - 1 && (
                      <Checkpoint
                        onRestore={() => drop(turn + 1, undefined, true)}
                      />
                    )}
                  </MessageScrollerItem>
                )
              })}
              {busy && !working && (
                <MessageScrollerItem messageId="replying">
                  <p role="status">
                    <TraceLine status="running">
                      <TraceIcon>
                        <LoaderCircleIcon className="animate-spin" />
                      </TraceIcon>
                      <TraceTitle>{t("replying")}</TraceTitle>
                    </TraceLine>
                  </p>
                </MessageScrollerItem>
              )}
              {errors.map((error, i) => (
                <MessageScrollerItem key={i} messageId={`error-${i}`}>
                  <Alert variant="destructive">
                    <TriangleAlertIcon />
                    <AlertDescription>{error}</AlertDescription>
                  </Alert>
                </MessageScrollerItem>
              ))}
            </Thread>
          )}
        </div>

        {plan.length > 0 && (
          <div className="rounded-xl border p-2">
            <Plan steps={plan} live={busy} />
          </div>
        )}

        <MessageQueue
          messages={queued.map((q) => q.text)}
          paused={paused || errors.length > 0}
          onRemove={(i) =>
            setQueue((all) => all.filter((q) => q !== queued[i]))
          }
          onResume={() => {
            setPaused(false)
            if (!blocked && !loading) void sendQueued(queued[0]!)
          }}
        />

        {!messages.length && !chatId && suggestions.length > 0 && (
          <Suggestions
            items={suggestions}
            onPick={(message) => void submit(message, false)}
          />
        )}

        {current &&
          (withCurrent ? (
            <Button
              variant="secondary"
              size="xs"
              className="self-start"
              aria-label={t("context.remove", { name: current.label })}
              onClick={() => includeCurrent(false)}
            >
              <span className="truncate">{current.label}</span>
              <XIcon data-icon="inline-end" />
            </Button>
          ) : (
            <Button
              variant="ghost"
              size="xs"
              className="self-start text-muted-foreground"
              onClick={() => includeCurrent(true)}
            >
              <PlusIcon data-icon="inline-start" />
              {t("context.add")}
            </Button>
          ))}

        <PromptInput
          ref={input}
          references={context.references}
          text={text}
          onText={setText}
          pictures={pictures}
          onPictures={setPictures}
          busy={blocked}
          onSubmit={() => void submit()}
          onStop={() => {
            setPaused(true)
            state.stop()
          }}
        >
          {chat?.context && <Context {...chat.context} cost={chat.cost} />}
          <ModelSelector
            providers={providers}
            value={state.model}
            onChange={state.setModel}
          />
          <EffortSelector effort={effort} onEffort={setEffort} />
        </PromptInput>
      </section>

      {canvas.open && (
        <Canvas
          canvas={canvas}
          busy={blocked}
          onSend={actions.onSend}
          renderFile={extension.renderFile}
        />
      )}

      <AlertDialog
        open={!!dropping}
        onOpenChange={(open) => !open && setDropping(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("checkpoint.restore")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("checkpoint.description")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                dropping?.()
                setDropping(null)
              }}
            >
              {t("checkpoint.restore")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t("deleteChat", { title: removing?.title ?? "" })}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {t("deleteDescription")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tc("cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (removing) void state.remove(removing.id)
                setConfirming(false)
              }}
            >
              {t("delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
