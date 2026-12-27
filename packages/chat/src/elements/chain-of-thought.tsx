"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import { StatusIcon } from "@workspace/chat/elements/status-icon"

/** A summary that opens into the steps taken. Open by itself while they run. */
export function ChainOfThought({
  names,
  count,
  failed,
  running,
  children,
}: {
  /** The tools called, in order. */
  names: string[]
  count: number
  failed: number
  running: boolean
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  const status = running ? "running" : failed ? "error" : undefined
  const used = [...new Set(names)].join(", ")
  const now = names.at(-1)
  return (
    <Trace>
      <TraceCollapsible open={open ?? running} onOpenChange={setOpen}>
        <TraceCollapsibleTrigger>
          <TraceLine status={status}>
            <TraceIcon>
              <StatusIcon status={status} />
            </TraceIcon>
            <TraceTitle>
              {running
                ? now
                  ? t("chain.running", { name: now })
                  : t("chain.working")
                : t("chain.worked", { count }) +
                  (failed ? t("chain.failed", { count: failed }) : "")}
            </TraceTitle>
            {!running && used && (
              <TraceDescription className="max-w-40 truncate">
                {used}
              </TraceDescription>
            )}
          </TraceLine>
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent keepMounted>
          <Trace>{children}</Trace>
        </TraceCollapsibleContent>
      </TraceCollapsible>
    </Trace>
  )
}
