"use client"

import { useTranslation } from "react-i18next"
import { ChevronRightIcon, WrenchIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"

import type { ChatPart } from "@/components/assistant/use-chat"

/** A tool the model called. One that is waiting shows what it would do, and asks. */
export function ToolCall({
  part,
  waiting,
  choice,
  onDecide,
}: {
  part: ChatPart
  /** The reply stopped here for an answer. */
  waiting: boolean
  choice?: boolean
  onDecide: (approved: boolean) => void
}) {
  const { t } = useTranslation("assistant")
  const state = waiting
    ? "waiting"
    : part.status === "done"
      ? "done"
      : part.status === "denied"
        ? "denied"
        : "running"
  const code =
    "max-h-60 overflow-auto rounded-md bg-muted p-2 font-mono text-xs whitespace-pre-wrap break-all"
  return (
    <Collapsible
      // Open while it waits: nobody should approve what they can't see.
      key={state}
      defaultOpen={waiting}
      className="w-full rounded-lg border p-2"
    >
      <CollapsibleTrigger className="group flex w-full items-center gap-2 text-left text-sm">
        <ChevronRightIcon className="size-4 shrink-0 transition-transform group-data-panel-open:rotate-90" />
        <WrenchIcon className="size-4 shrink-0 text-muted-foreground" />
        <span className="min-w-0 flex-1 truncate font-mono">{part.name}</span>
        <Badge variant={state === "denied" ? "destructive" : "secondary"}>
          {t(`tool.${state}`)}
        </Badge>
      </CollapsibleTrigger>
      <CollapsibleContent className="mt-2 flex flex-col gap-2">
        <p className="text-xs text-muted-foreground">{t("tool.arguments")}</p>
        <pre className={code}>{part.args}</pre>
        {part.result !== null && (
          <>
            <p className="text-xs text-muted-foreground">{t("tool.result")}</p>
            <pre className={code}>{part.result}</pre>
          </>
        )}
      </CollapsibleContent>
      {waiting && (
        <div className="mt-2 flex gap-2">
          <Button
            size="sm"
            variant={choice === true ? "default" : "outline"}
            aria-pressed={choice === true}
            onClick={() => onDecide(true)}
          >
            {t("tool.approve")}
          </Button>
          <Button
            size="sm"
            variant={choice === false ? "destructive" : "outline"}
            aria-pressed={choice === false}
            onClick={() => onDecide(false)}
          >
            {t("tool.deny")}
          </Button>
        </div>
      )}
    </Collapsible>
  )
}
