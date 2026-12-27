"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BookmarkIcon,
  BoxIcon,
  BotIcon,
  CheckIcon,
  ChevronDownIcon,
  CopyIcon,
  LoaderCircleIcon,
  PencilIcon,
  PlusIcon,
  RotateCcwIcon,
  ThumbsDownIcon,
  ThumbsUpIcon,
  FileTextIcon,
  Trash2Icon,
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
import { Bubble, BubbleContent } from "@workspace/ui/components/bubble"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@workspace/ui/components/empty"
import { Marker, MarkerContent } from "@workspace/ui/components/marker"
import {
  Message,
  MessageContent,
  MessageFooter,
} from "@workspace/ui/components/message"
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@workspace/ui/components/message-scroller"
import {
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"
import { cn } from "@workspace/ui/lib/utils"

import {
  ChainOfThought,
  Reasoning,
} from "@/components/assistant/chain-of-thought"
import { CodeViewer } from "@/components/assistant/code-viewer"
import {
  Composer,
  ContextMeter,
  dataUrl,
  extras,
  type Attached,
} from "@/components/assistant/composer"
import { FileTree } from "@/components/assistant/file-tree"
import { Markdown } from "@/components/assistant/markdown"
import { ModelPicker } from "@/components/assistant/model-picker"
import { Plan } from "@/components/assistant/plan"
import { QuestionCard } from "@/components/assistant/question-card"
import { Queue } from "@/components/assistant/queue"
import { args } from "@/components/assistant/results"
import { Sources } from "@/components/assistant/sources"
import { family, Task } from "@/components/assistant/task"
import { ToolCall } from "@/components/assistant/tool-call"
import {
  useChat,
  type Answers,
  type ChatMessage,
  type Conversation,
  type Effort,
} from "@/components/assistant/use-chat"
import { useModels } from "@/components/assistant/use-models"
import { useAuth } from "@/components/auth-provider"
import { AgentUI, isUiCall } from "@/components/studio/agent-ui"
import { VersionFiles } from "@/components/studio/asset-files"

/** Set when the chat is in the side panel, not on its own page. */
type Panel = { open: boolean; onClose: () => void }

export function Chat({ panel }: { panel?: Panel }) {
  const { user } = useAuth()
  const { t } = useTranslation("ai")
  // The server refuses everyone else; this is only so they see why.
  if (!user.is_admin) return <p>{t("adminOnly")}</p>
  return <AdminChat panel={panel} />
}

/** The parts to draw: not the plan's calls, which show above the message box, and
 * thinking from either side of one as a single block. */
function visible(parts: ChatMessage["parts"]) {
  const shown: ChatMessage["parts"] = []
  for (const part of parts) {
    if (part.name === "write_plan") continue
    const last = shown.at(-1)
    if (part.type === "thinking" && last?.type === "thinking") {
      shown[shown.length - 1] = {
        ...last,
        text: `${last.text}\n\n${part.text}`,
      }
    } else shown.push(part)
  }
  return shown
}

type Block =
  { steps: ChatMessage["parts"] } | { part: ChatMessage["parts"][number] }

/** Thinking and tool calls in a row make one chain. Text stands alone, and so does a call
 * that waits for the person: they have to see it. */
function blocks(parts: ChatMessage["parts"], waits: (id: string) => boolean) {
  const found: Block[] = []
  for (const part of visible(parts)) {
    const step =
      part.type === "thinking" ||
      (part.type === "tool" &&
        !waits(part.id) &&
        // What the agent shows the person is not a step on the way.
        !(isUiCall(part.name) && part.status === "done"))
    const last = found.at(-1)
    if (!step) found.push({ part })
    else if (last && "steps" in last) last.steps.push(part)
    else found.push({ steps: [part] })
  }
  return found
}

type Part = ChatMessage["parts"][number]

const EMPTY_PART = {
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
}

/** Tool calls of one kind in a row make one task. */
function tasks(steps: Part[]) {
  const found: Part[][] = []
  for (const part of steps) {
    const last = found.at(-1)?.at(-1)
    if (
      part.type === "tool" &&
      last?.type === "tool" &&
      family(part.name ?? "") === family(last.name ?? "")
    )
      found.at(-1)!.push(part)
    else found.push([part])
  }
  return found
}

const textOf = (message: ChatMessage) =>
  message.parts
    .filter((p) => p.type === "text")
    .map((p) => p.text)
    .join("\n\n")

/** The asset versions a reply's calls named, to look at from the chat. */
function versionsOf(parts: Part[]) {
  const found = new Map<string, { asset: string; version: string }>()
  for (const part of parts) {
    const { asset_id: asset, version } = args(part.args)
    if (
      part.status === "done" &&
      typeof asset === "string" &&
      typeof version === "string" &&
      /^v\d{4}$/.test(version)
    )
      found.set(`${asset} ${version}`, { asset, version })
  }
  return [...found.values()]
}

/** The files a reply's calls wrote, each with what the call gave back. */
function changedFiles(parts: Part[]) {
  const found = new Map<string, string>()
  for (const part of parts) {
    const given = args(part.args)
    const path = given.file_path ?? given.path
    if (
      part.status === "done" &&
      typeof path === "string" &&
      /edit|write|create_file|patch/i.test(part.name)
    )
      found.set(path, part.result ?? "")
  }
  return found
}

function Changes({ parts }: { parts: Part[] }) {
  const [picked, setPicked] = React.useState<string>()
  const files = changedFiles(parts)
  if (!files.size) return null
  return (
    <div className="flex w-full min-w-0 flex-col gap-2 rounded-lg border p-2">
      <FileTree
        paths={[...files.keys()]}
        selected={picked}
        onSelect={setPicked}
      />
      {picked && <CodeViewer title={picked} code={files.get(picked) ?? ""} />}
    </div>
  )
}

function CopyButton({ text }: { text: string }) {
  const { t } = useTranslation("assistant")
  const [copied, setCopied] = React.useState(false)
  return (
    <Button
      variant="ghost"
      size="icon-xs"
      aria-label={t("actions.copy")}
      title={t("actions.copy")}
      onClick={() =>
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 2000)
        })
      }
    >
      {copied ? <CheckIcon /> : <CopyIcon />}
    </Button>
  )
}

type Queued = {
  chat: string
  text: string
  effort: Effort
  pictures: Attached[]
}

function AdminChat({ panel }: { panel?: Panel }) {
  const { t } = useTranslation("assistant")
  const { t: tc } = useTranslation("common")
  const state = useChat()
  const { chats, chatId, chat, reply, errors, busy } = state
  const { providers, reload } = useModels()
  // A page can hand over what to ask (`?ask=`); the person still reads it and sends it.
  const [text, setText] = React.useState(() =>
    panel || typeof window === "undefined"
      ? ""
      : (new URLSearchParams(window.location.search).get("ask") ?? "").slice(
          0,
          4000
        )
  )
  // And which chat to ask it in (`?chat=`).
  const select = React.useRef(state.select)
  const inPanel = !!panel
  React.useEffect(() => {
    if (inPanel) return
    const id = new URLSearchParams(window.location.search).get("chat")
    if (id) select.current(id)
  }, [inPanel])
  // Approve or deny for a tool, answers (or null, skipped) for a question.
  const [choices, setChoices] = React.useState<
    Record<string, boolean | Answers | null>
  >({})
  const [effort, setEffort] = React.useState<Effort>("auto")
  const [pictures, setPictures] = React.useState<Attached[]>([])
  const [queue, setQueue] = React.useState<Queued[]>([])
  const [paused, setPaused] = React.useState(false)
  // Asked before messages are dropped.
  const [dropping, setDropping] = React.useState<(() => void) | null>(null)
  const [viewing, setViewing] = React.useState<{
    asset: string
    version: string
  } | null>(null)
  const [removing, setRemoving] = React.useState<Conversation | null>(null)
  // Kept apart, so the dialog still names the chat while it closes.
  const [confirming, setConfirming] = React.useState(false)
  const input = React.useRef<HTMLTextAreaElement>(null)
  const shown = panel?.open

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
    const sent = fromBox ? pictures : []
    if (fromBox) {
      setText("")
      setPictures([])
    }
    if (blocked && chatId) {
      setQueue((all) => [
        ...all,
        { chat: chatId, text: message, effort, pictures: sent },
      ])
      return
    }
    setPaused(false)
    const ok = await state.send(message, { effort, ...extras(sent) })
    if (!ok && fromBox) {
      setText(message)
      setPictures(sent)
    }
  }

  const sendNext = React.useEffectEvent(() => {
    const next = queued[0]
    if (!next) return
    setQueue((all) => all.filter((q) => q !== next))
    void state.send(next.text, {
      effort: next.effort,
      ...extras(next.pictures),
    })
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

  function attachedTo(message: ChatMessage): Attached[] {
    return message.parts
      .filter((p) => p.type === "file")
      .map((p, i) => {
        if (!p.url) return { name: p.name ?? "", text: p.text ?? "" }
        const [head = "", data = ""] = p.url.split(",")
        return { name: `${i + 1}`, media_type: head.slice(5, -7), data }
      })
  }

  const current = chats?.find((c) => c.id === chatId)
  const waits = (id: string) => waiting.includes(id) || asking.includes(id)
  // A chain that is running already says the reply is going.
  const last = messages.at(-1)
  const tail =
    last?.role === "assistant" ? blocks(last.parts, waits).at(-1) : undefined
  const working = !!tail && "steps" in tail

  const suggestions = [
    t("suggestions.make"),
    t("suggestions.latest"),
    t("suggestions.library"),
  ]

  function toolCall(part: ChatMessage["parts"][number], live: boolean) {
    return (
      <ToolCall
        key={part.id}
        part={part}
        waiting={waits(part.id)}
        live={live}
        choice={choices[part.id] as boolean | undefined}
        onDecide={(approved) =>
          asking.includes(part.id)
            ? void state.allow(part.id, approved)
            : decide(part.id, approved)
        }
      />
    )
  }

  /** One message's parts. `live` while its reply is still going. */
  function drawn(message: ChatMessage, live: boolean, latest: boolean) {
    const all = blocks(message.parts, waits)
    return all.map((block, j) => {
      if ("steps" in block) {
        const running = live && j === all.length - 1
        return (
          <ChainOfThought
            key={j}
            names={block.steps
              .filter((p) => p.type === "tool")
              .map((p) => p.name ?? "")}
            count={block.steps.length}
            failed={
              block.steps.filter(
                (p) => p.status === "denied" || p.status === "error"
              ).length
            }
            running={running}
          >
            {tasks(block.steps).map((group, k, all) => {
              const [first] = group
              const last = running && k === all.length - 1
              if (first!.type !== "tool")
                return (
                  <Reasoning
                    key={k}
                    text={first!.text ?? ""}
                    seconds={first!.seconds}
                    live={last && !first!.seconds}
                  />
                )
              if (group.length === 1) return toolCall(first!, live)
              return (
                <Task
                  key={k}
                  kind={family(first!.name ?? "")}
                  note={t("task.steps", { count: group.length })}
                  running={last}
                  failed={group.some((p) => p.status === "error")}
                >
                  {group.map((part) => toolCall(part, live))}
                </Task>
              )
            })}
          </ChainOfThought>
        )
      }
      const { part } = block
      if (part.questions && waits(part.id)) {
        return (
          <QuestionCard
            key={part.id}
            part={part}
            choice={choices[part.id] as Answers | null | undefined}
            onAnswer={(answers) =>
              asking.includes(part.id)
                ? void state.answer(part.id, answers)
                : decide(part.id, answers)
            }
          />
        )
      }
      if (part.type === "tool") {
        if (isUiCall(part.name ?? "") && part.status === "done")
          return (
            <AgentUI
              key={part.id}
              call={part.args ?? ""}
              disabled={!latest || busy}
              onSend={(answer) => void submit(answer, false)}
            />
          )
        return toolCall(part, live)
      }
      if (part.type === "file" && !part.url)
        return (
          <div key={j} className="flex items-center gap-2 self-end text-sm">
            <FileTextIcon className="size-4 text-muted-foreground" />
            {part.name}
          </div>
        )
      if (part.type === "file")
        return (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={j}
            src={part.url}
            alt=""
            className="max-h-48 self-end rounded-lg border"
          />
        )
      return message.role === "user" ? (
        <Bubble key={j} align="end" variant="muted">
          <BubbleContent className="whitespace-pre-wrap">
            {part.text}
          </BubbleContent>
        </Bubble>
      ) : (
        <Markdown key={j}>{part.text ?? ""}</Markdown>
      )
    })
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
      {panel ? (
        <div className="flex items-center gap-1">
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="sm"
                  className="min-w-0 flex-1 justify-start"
                />
              }
            >
              <span className="truncate">{current?.title ?? t("chats")}</span>
              <ChevronDownIcon data-icon="inline-end" />
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              {chats?.map((c) => (
                <DropdownMenuItem key={c.id} onClick={() => state.select(c.id)}>
                  <span className="truncate">{c.title}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t("newChat")}
            title={t("newChat")}
            onClick={() => state.select(null)}
          >
            <PlusIcon />
          </Button>
          {current && (
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t("deleteChat", { title: current.title })}
              onClick={() => askToRemove(current)}
            >
              <Trash2Icon />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t("closePanel")}
            title={t("closePanel")}
            onClick={panel.onClose}
          >
            <XIcon />
          </Button>
        </div>
      ) : (
        <aside
          aria-label={t("chats")}
          className="flex max-h-32 shrink-0 flex-col gap-1 overflow-y-auto lg:max-h-none lg:w-56"
        >
          <Button
            variant="outline"
            size="sm"
            className="shrink-0 justify-start"
            onClick={() => state.select(null)}
          >
            <PlusIcon data-icon="inline-start" />
            {t("newChat")}
          </Button>
          {chats?.map((c) => (
            <div key={c.id} className="flex shrink-0 items-center gap-1">
              <Button
                variant={c.id === chatId ? "secondary" : "ghost"}
                size="sm"
                className="min-w-0 flex-1 justify-start"
                aria-current={c.id === chatId ? "page" : undefined}
                onClick={() => state.select(c.id)}
              >
                <span className="truncate">{c.title}</span>
              </Button>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={t("deleteChat", { title: c.title })}
                onClick={() => askToRemove(c)}
              >
                <Trash2Icon />
              </Button>
            </div>
          ))}
        </aside>
      )}

      <section className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col gap-3">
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
            <MessageScrollerProvider key={chatId} autoScroll>
              <MessageScroller>
                <MessageScrollerViewport>
                  <MessageScrollerContent aria-busy={busy}>
                    {messages.map((message, i) => {
                      const mine = message.role === "user"
                      // Which of the admin's messages this is, or replies to.
                      const turn =
                        messages
                          .slice(0, i + 1)
                          .filter((m) => m.role === "user").length - 1
                      const live = busy && i === messages.length - 1
                      const asked = messages
                        .slice(0, i)
                        .filter((m) => m.role === "user")
                        .at(-1)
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
                          <Message align={mine ? "end" : "start"}>
                            <MessageContent className="gap-3">
                              {drawn(message, live, i === messages.length - 1)}
                              {!mine && !live && (
                                <>
                                  <Changes parts={message.parts} />
                                  {versionsOf(message.parts).map((v) => (
                                    <Button
                                      key={`${v.asset} ${v.version}`}
                                      variant="outline"
                                      size="sm"
                                      className="self-start"
                                      onClick={() => setViewing(v)}
                                    >
                                      <BoxIcon data-icon="inline-start" />
                                      {t("actions.view", v)}
                                    </Button>
                                  ))}
                                  <Sources parts={message.parts} />
                                </>
                              )}
                              {!live && (
                                <MessageFooter className="gap-1 px-0">
                                  {textOf(message) && (
                                    <CopyButton text={textOf(message)} />
                                  )}
                                  {mine && !busy && turn >= 0 && (
                                    <Button
                                      variant="ghost"
                                      size="icon-xs"
                                      aria-label={t("actions.edit")}
                                      title={t("actions.edit")}
                                      onClick={() =>
                                        drop(turn, () => {
                                          setText(textOf(message))
                                          setPictures(attachedTo(message))
                                          input.current?.focus()
                                        })
                                      }
                                    >
                                      <PencilIcon />
                                    </Button>
                                  )}
                                  {!mine &&
                                    !busy &&
                                    !waiting.length &&
                                    asked && (
                                      <Button
                                        variant="ghost"
                                        size="icon-xs"
                                        aria-label={t("actions.retry")}
                                        title={t("actions.retry")}
                                        onClick={() =>
                                          drop(
                                            turn,
                                            () =>
                                              void state.send(textOf(asked), {
                                                effort,
                                                ...extras(attachedTo(asked)),
                                              })
                                          )
                                        }
                                      >
                                        <RotateCcwIcon />
                                      </Button>
                                    )}
                                  {!mine &&
                                    !busy &&
                                    !waiting.length &&
                                    turn >= 0 &&
                                    (["good", "bad"] as const).map((rating) => {
                                      const Icon =
                                        rating === "good"
                                          ? ThumbsUpIcon
                                          : ThumbsDownIcon
                                      const on = message.rating === rating
                                      return (
                                        <Button
                                          key={rating}
                                          variant={on ? "secondary" : "ghost"}
                                          size="icon-xs"
                                          aria-pressed={on}
                                          aria-label={t(`actions.${rating}`)}
                                          title={t(`actions.${rating}`)}
                                          onClick={() =>
                                            void state.rate(
                                              turn,
                                              on ? null : rating
                                            )
                                          }
                                        >
                                          <Icon />
                                        </Button>
                                      )
                                    })}
                                </MessageFooter>
                              )}
                            </MessageContent>
                          </Message>
                          {!mine && !busy && i < messages.length - 1 && (
                            <Marker variant="separator" className="mt-3">
                              <MarkerContent className="inline-flex items-center gap-2">
                                <BookmarkIcon className="size-3.5" />
                                {t("checkpoint.label")}
                                <Button
                                  size="xs"
                                  variant="outline"
                                  onClick={() =>
                                    drop(turn + 1, undefined, true)
                                  }
                                >
                                  {t("checkpoint.restore")}
                                </Button>
                              </MarkerContent>
                            </Marker>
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
                  </MessageScrollerContent>
                </MessageScrollerViewport>
                <MessageScrollerButton />
              </MessageScroller>
            </MessageScrollerProvider>
          )}
        </div>

        {plan.length > 0 && (
          <div className="rounded-xl border p-2">
            <Plan steps={plan} live={busy} />
          </div>
        )}

        <Queue
          messages={queued.map((q) => q.text)}
          paused={paused || errors.length > 0}
          onRemove={(i) =>
            setQueue((all) => all.filter((q) => q !== queued[i]))
          }
          onResume={() => {
            setPaused(false)
            if (!blocked) {
              const next = queued[0]!
              setQueue((all) => all.filter((q) => q !== next))
              void state.send(next.text, {
                effort: next.effort,
                ...extras(next.pictures),
              })
            }
          }}
        />

        {!messages.length && !chatId && (
          <div className="flex gap-2 overflow-x-auto">
            {suggestions.map((suggestion) => (
              <Button
                key={suggestion}
                variant="outline"
                size="sm"
                className="shrink-0"
                onClick={() => void submit(suggestion, false)}
              >
                {suggestion}
              </Button>
            ))}
          </div>
        )}

        <Composer
          ref={input}
          text={text}
          onText={setText}
          pictures={pictures}
          onPictures={setPictures}
          effort={effort}
          onEffort={setEffort}
          busy={blocked}
          onSubmit={() => void submit()}
          onStop={() => {
            setPaused(true)
            state.stop()
          }}
        >
          {chat?.context && (
            <ContextMeter context={chat.context} cost={chat.cost} />
          )}
          <ModelPicker
            providers={providers}
            value={state.model}
            onChange={state.setModel}
          />
        </Composer>
      </section>

      <Dialog
        open={!!viewing}
        onOpenChange={(open) => !open && setViewing(null)}
      >
        <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{viewing?.asset}</DialogTitle>
            <DialogDescription>{viewing?.version}</DialogDescription>
          </DialogHeader>
          {viewing && <VersionFiles {...viewing} />}
        </DialogContent>
      </Dialog>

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
