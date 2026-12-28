"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  CheckIcon,
  CopyIcon,
  PencilIcon,
  RotateCcwIcon,
  ThumbsDownIcon,
  ThumbsUpIcon,
} from "lucide-react"

import { Bubble, BubbleContent } from "@workspace/ui/components/bubble"
import { Button } from "@workspace/ui/components/button"
import {
  Message,
  MessageContent,
  MessageFooter,
} from "@workspace/ui/components/message"

import { ChainOfThought } from "@workspace/chat/elements/chain-of-thought"
import { MessageAction } from "@workspace/chat/elements/message"
import { Reasoning } from "@workspace/chat/elements/reasoning"
import { Sources } from "@workspace/chat/elements/sources"
import type { Source } from "@workspace/chat/types"
import { Task } from "@workspace/chat/elements/task"
import { Markdown } from "@workspace/chat/markdown"
import {
  blocks,
  tasks,
  textOf,
  type Part,
  isDrawn,
} from "@workspace/assistant/message-parts"
import { ChangesPart } from "@workspace/assistant/parts/changes-part"
import { FilePart } from "@workspace/assistant/parts/file-part"
import { QuestionPart } from "@workspace/assistant/parts/question-part"
import { ToolPart } from "@workspace/assistant/parts/tool-part"
import { family } from "@workspace/assistant/results"
import type {
  Answers,
  ChatMessage,
  Rating,
} from "@workspace/assistant/use-chat"
import { AgentUI } from "@workspace/assistant/agent-ui"
import { isSurface, type Surface } from "@workspace/assistant/surfaces"
import { CanvasLink, type CanvasState } from "@workspace/assistant/canvas"
import type { AssistantExtension } from "@workspace/assistant/extension"

/** What can be done from inside a message. */
export type MessageActions = {
  waits: (id: string) => boolean
  choice: (id: string) => boolean | Answers | null | undefined
  onDecide: (id: string, approved: boolean) => void
  onAnswer: (id: string, answers: Answers | null) => void
  onSend: (message: string) => void
  extension: AssistantExtension
  canvas: CanvasState
  /** What each call that draws shows, by the call's id. */
  drawn: Map<string, Surface>
}

function sourcesOf(parts: Part[]) {
  const found = new Map<string, Source>()
  for (const part of parts)
    for (const source of part.sources ?? []) found.set(source.url, source)
  return [...found.values()]
}

function CopyAction({ text }: { text: string }) {
  const { t } = useTranslation("assistant")
  const [copied, setCopied] = React.useState(false)
  return (
    <MessageAction
      label={t("actions.copy")}
      onClick={() =>
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 2000)
        })
      }
    >
      {copied ? <CheckIcon /> : <CopyIcon />}
    </MessageAction>
  )
}

/** One turn: the person's message, or the reply with its actions. */
export function ChatMessageView({
  message,
  live,
  latest,
  busy,
  actions,
  onEdit,
  onRetry,
  onRate,
}: {
  message: ChatMessage
  /** Its reply is still going. */
  live: boolean
  /** The last of the thread. */
  latest: boolean
  /** Some reply is going. */
  busy: boolean
  actions: MessageActions
  /** Each set only when it can be done. */
  onEdit?: () => void
  onRetry?: () => void
  onRate?: (rating: Rating) => void
}) {
  const { t } = useTranslation("assistant")
  const mine = message.role === "user"
  const Extras = actions.extension.ReplyExtras
  const text = textOf(message)

  function toolCall(part: Part) {
    return (
      <ToolPart
        key={part.id}
        part={part}
        waiting={actions.waits(part.id)}
        live={live}
        choice={actions.choice(part.id) as boolean | undefined}
        onDecide={(approved) => actions.onDecide(part.id, approved)}
      />
    )
  }

  const all = blocks(message.parts, actions.waits)
  const drawn = all.map((block, j) => {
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
          {tasks(block.steps).map((group, k, groups) => {
            const first = group[0]!
            const last = running && k === groups.length - 1
            if (first.type !== "tool")
              return (
                <Reasoning
                  key={k}
                  text={first.text ?? ""}
                  seconds={first.seconds}
                  live={last && !first.seconds}
                />
              )
            if (group.length === 1) return toolCall(first)
            return (
              <Task
                key={k}
                kind={family(first.name ?? "")}
                note={t("task.steps", { count: group.length })}
                running={last}
                failed={group.some((p) => p.status === "error")}
              >
                {group.map(toolCall)}
              </Task>
            )
          })}
        </ChainOfThought>
      )
    }
    const { part } = block
    if (part.questions && actions.waits(part.id))
      return (
        <QuestionPart
          key={part.id}
          part={part}
          choice={actions.choice(part.id) as Answers | null | undefined}
          onAnswer={(answers) => actions.onAnswer(part.id, answers)}
        />
      )
    if (part.type === "tool") {
      if (!isDrawn(part)) return toolCall(part)
      const shown = actions.drawn.get(part.id)
      if (!shown) return toolCall(part)
      const call = shown.call
      const surface = actions.canvas.available && isSurface(call)
      const link = surface && (
        <CanvasLink surface={shown} canvas={actions.canvas} />
      )
      // On the canvas it is not drawn a second time here.
      if (surface && actions.canvas.open)
        return <React.Fragment key={part.id}>{link}</React.Fragment>
      return (
        <React.Fragment key={part.id}>
          <AgentUI
            call={call}
            disabled={!latest || busy}
            onSend={actions.onSend}
            renderFile={actions.extension.renderFile}
          />
          {link}
        </React.Fragment>
      )
    }
    if (part.type === "file") return <FilePart key={j} part={part} />
    return mine ? (
      <Bubble key={j} align="end" variant="muted">
        <BubbleContent className="whitespace-pre-wrap">
          {part.text}
        </BubbleContent>
      </Bubble>
    ) : (
      <Markdown key={j}>{part.text ?? ""}</Markdown>
    )
  })

  return (
    <Message align={mine ? "end" : "start"}>
      <MessageContent className="gap-3">
        {drawn}
        {!mine && !live && (
          <>
            <ChangesPart parts={message.parts} />
            {Extras && <Extras parts={message.parts} />}
            <Sources sources={sourcesOf(message.parts)} />
          </>
        )}
        {!live && (
          <MessageFooter className="gap-1 px-0">
            {text && <CopyAction text={text} />}
            {onEdit && (
              <MessageAction label={t("actions.edit")} onClick={onEdit}>
                <PencilIcon />
              </MessageAction>
            )}
            {onRetry && (
              <MessageAction label={t("actions.retry")} onClick={onRetry}>
                <RotateCcwIcon />
              </MessageAction>
            )}
            {onRate &&
              (["good", "bad"] as const).map((rating) => {
                const Icon = rating === "good" ? ThumbsUpIcon : ThumbsDownIcon
                const on = message.rating === rating
                return (
                  <MessageAction
                    key={rating}
                    label={t(`actions.${rating}`)}
                    aria-pressed={on}
                    onClick={() => onRate(on ? null : rating)}
                  >
                    <Icon className={on ? "fill-current" : undefined} />
                  </MessageAction>
                )
              })}
          </MessageFooter>
        )}
      </MessageContent>
    </Message>
  )
}
