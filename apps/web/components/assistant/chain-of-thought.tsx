"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BrainIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  LoaderCircleIcon,
} from "lucide-react"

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

/** The model's thinking: open while it thinks, closed when it is done. */
export function Reasoning({
  text,
  seconds,
  live,
}: {
  text: string
  /** How long it took, once it has. */
  seconds?: number | null
  live: boolean
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  return (
    <TraceCollapsible open={open ?? live} onOpenChange={setOpen}>
      <TraceCollapsibleTrigger>
        <TraceLine status={live ? "running" : undefined}>
          <TraceIcon>
            <BrainIcon />
          </TraceIcon>
          <TraceTitle>
            {seconds
              ? t("thoughtFor", { seconds })
              : t(live ? "thinking" : "thought")}
          </TraceTitle>
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="max-h-60 overflow-auto whitespace-pre-wrap">
        {text}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}

/**
 * One task: the steps taken in a row, under a line that says what is being done and then what
 * was done. Open by itself while they run.
 */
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
  const Icon = running
    ? LoaderCircleIcon
    : failed
      ? CircleAlertIcon
      : CircleCheckIcon
  const used = [...new Set(names)].join(", ")
  const now = names.at(-1)
  return (
    <Trace>
      <TraceCollapsible open={open ?? running} onOpenChange={setOpen}>
        <TraceCollapsibleTrigger>
          <TraceLine
            status={running ? "running" : failed ? "error" : undefined}
          >
            <TraceIcon>
              <Icon className={running ? "animate-spin" : undefined} />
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
