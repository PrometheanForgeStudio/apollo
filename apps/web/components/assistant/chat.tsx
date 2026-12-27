"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"
import {
  ChevronDownIcon,
  ChevronRightIcon,
  PlusIcon,
  SendIcon,
  SquareIcon,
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
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import { Message, MessageContent } from "@workspace/ui/components/message"
import { Spinner } from "@workspace/ui/components/spinner"
import { Textarea } from "@workspace/ui/components/textarea"
import { cn } from "@workspace/ui/lib/utils"

import { ModelPicker } from "@/components/assistant/model-picker"
import { Plan } from "@/components/assistant/plan"
import { QuestionCard } from "@/components/assistant/question-card"
import { ToolCall } from "@/components/assistant/tool-call"
import {
  useChat,
  type Answers,
  type ChatMessage,
  type Conversation,
} from "@/components/assistant/use-chat"
import { useModels } from "@/components/assistant/use-models"
import { useAuth } from "@/components/auth-provider"

const MARKDOWN =
  "flex flex-col gap-2 [&_a]:underline [&_code]:font-mono [&_code]:text-[0.9em] [&_h1]:font-bold [&_h2]:font-bold [&_h3]:font-bold [&_ol]:list-decimal [&_ol]:pl-5 [&_pre]:overflow-auto [&_pre]:rounded-md [&_pre]:bg-muted [&_pre]:p-2 [&_table]:block [&_table]:overflow-auto [&_td]:border [&_td]:px-2 [&_th]:border [&_th]:px-2 [&_ul]:list-disc [&_ul]:pl-5"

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
  const [removing, setRemoving] = React.useState<Conversation | null>(null)
  // Kept apart, so the dialog still names the chat while it closes.
  const [confirming, setConfirming] = React.useState(false)
  const end = React.useRef<HTMLDivElement>(null)
  const input = React.useRef<HTMLTextAreaElement>(null)
  const shown = panel?.open

  const messages: ChatMessage[] = [...(chat?.messages ?? [])]
  if (reply?.prompt) {
    messages.push({
      role: "user",
      parts: [
        {
          type: "text",
          text: reply.prompt,
          id: "",
          name: "",
          args: "",
          result: null,
          status: null,
          questions: null,
        },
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

  React.useEffect(() => {
    end.current?.scrollIntoView({ block: "end" })
  }, [chat, reply, shown])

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

  async function submit() {
    const message = text.trim()
    if (!message || busy) return
    setText("")
    if (!(await state.send(message))) setText(message)
  }

  const current = chats?.find((c) => c.id === chatId)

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
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto">
          {!messages.length && !chatId && (
            <p className="m-auto text-center text-muted-foreground">
              {t("empty")}
            </p>
          )}
          {messages.map((message, i) => (
            <Message key={i} align={message.role === "user" ? "end" : "start"}>
              <MessageContent>
                {visible(message.parts).map((part, j) => {
                  if (part.questions && waiting.includes(part.id)) {
                    return (
                      <QuestionCard
                        key={part.id}
                        part={part}
                        choice={choices[part.id] as Answers | null | undefined}
                        onAnswer={(answers) => decide(part.id, answers)}
                      />
                    )
                  }
                  if (part.type === "tool") {
                    return (
                      <ToolCall
                        key={part.id}
                        part={part}
                        waiting={
                          waiting.includes(part.id) || asking.includes(part.id)
                        }
                        choice={choices[part.id] as boolean | undefined}
                        onDecide={(approved) =>
                          asking.includes(part.id)
                            ? void state.allow(part.id, approved)
                            : decide(part.id, approved)
                        }
                      />
                    )
                  }
                  if (part.type === "thinking") {
                    return (
                      <Collapsible key={j} className="w-full text-sm">
                        <CollapsibleTrigger className="group flex items-center gap-1 text-muted-foreground">
                          <ChevronRightIcon className="size-4 transition-transform group-data-panel-open:rotate-90" />
                          {t("thinking")}
                        </CollapsibleTrigger>
                        <CollapsibleContent className="mt-1 max-h-60 overflow-auto border-l pl-3 whitespace-pre-wrap text-muted-foreground">
                          {part.text}
                        </CollapsibleContent>
                      </Collapsible>
                    )
                  }
                  return message.role === "user" ? (
                    <Bubble key={j} align="end">
                      <BubbleContent className="whitespace-pre-wrap">
                        {part.text}
                      </BubbleContent>
                    </Bubble>
                  ) : (
                    <div key={j} className={MARKDOWN}>
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {part.text}
                      </ReactMarkdown>
                    </div>
                  )
                })}
              </MessageContent>
            </Message>
          ))}
          {busy && (
            <p
              role="status"
              className="flex items-center gap-2 text-sm text-muted-foreground"
            >
              <Spinner />
              {t("replying")}
            </p>
          )}
          {errors.map((error, i) => (
            <Alert key={i} variant="destructive">
              <TriangleAlertIcon />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ))}
          <div ref={end} />
        </div>

        {plan.length > 0 && <Plan steps={plan} />}

        <form
          className="flex flex-col gap-2 rounded-xl border p-2"
          onSubmit={(e) => {
            e.preventDefault()
            void submit()
          }}
        >
          <Textarea
            ref={input}
            aria-label={t("message")}
            placeholder={t("message")}
            value={text}
            rows={2}
            className="max-h-40 resize-none border-0 shadow-none focus-visible:ring-0 dark:bg-transparent"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault()
                void submit()
              }
            }}
          />
          <div className="flex items-center justify-end gap-2">
            <ModelPicker
              providers={providers}
              value={state.model}
              onChange={state.setModel}
            />
            {busy ? (
              <Button
                type="button"
                size="icon-sm"
                variant="outline"
                aria-label={t("stop")}
                onClick={state.stop}
              >
                <SquareIcon />
              </Button>
            ) : (
              <Button
                type="submit"
                size="icon-sm"
                aria-label={t("send")}
                disabled={!text.trim()}
              >
                <SendIcon />
              </Button>
            )}
          </div>
        </form>
      </section>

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
