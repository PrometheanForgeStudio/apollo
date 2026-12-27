"use client"

import { useTranslation } from "react-i18next"
import { CircleIcon, ListTodoIcon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

/** Messages written while a reply was going. They are sent one after another. */
export function MessageQueue({
  messages,
  paused,
  onRemove,
  onResume,
}: {
  messages: string[]
  /** Held back after Stop or a failure, until the person says to go on. */
  paused: boolean
  onRemove: (index: number) => void
  onResume: () => void
}) {
  const { t } = useTranslation("assistant")
  if (!messages.length) return null
  return (
    <Trace className="rounded-xl border p-2">
      <TraceCollapsible defaultOpen>
        <TraceCollapsibleTrigger>
          <TraceLine>
            <TraceIcon>
              <ListTodoIcon />
            </TraceIcon>
            <TraceTitle>
              {t("queue.title", { count: messages.length })}
            </TraceTitle>
          </TraceLine>
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent>
          <ul className="flex max-h-32 flex-col gap-1 overflow-y-auto">
            {messages.map((message, i) => (
              <li key={i} className="flex items-center gap-2">
                <CircleIcon className="size-3.5 shrink-0" />
                <span className="min-w-0 flex-1 truncate text-sm">
                  {message}
                </span>
                <Button
                  variant="ghost"
                  size="icon-xs"
                  aria-label={t("queue.remove")}
                  onClick={() => onRemove(i)}
                >
                  <XIcon />
                </Button>
              </li>
            ))}
          </ul>
        </TraceCollapsibleContent>
      </TraceCollapsible>
      {paused && (
        <Button
          size="sm"
          variant="outline"
          className="self-start"
          onClick={onResume}
        >
          {t("queue.send")}
        </Button>
      )}
    </Trace>
  )
}
