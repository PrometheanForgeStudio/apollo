"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { BotIcon } from "lucide-react"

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

import { StatusIcon, type Status } from "@workspace/chat/elements/status-icon"
import type { HelperStep } from "@workspace/chat/types"

/** A helper's run, with its tool calls and result. */
export function Subagent({
  name,
  task,
  steps,
  result,
  status,
  note,
}: {
  name: string
  task: string
  steps?: HelperStep[] | null
  result?: string | null
  status: Status
  note?: string
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  return (
    <TraceCollapsible
      open={open ?? status === "running"}
      onOpenChange={setOpen}
    >
      <TraceCollapsibleTrigger>
        <TraceLine status={status}>
          <TraceIcon>
            <StatusIcon status={status} done={BotIcon} />
          </TraceIcon>
          <TraceTitle>{t("subagent", { name })}</TraceTitle>
          {note && <TraceDescription>{note}</TraceDescription>}
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted className="flex flex-col gap-3">
        <p className="text-sm">{task}</p>
        <Trace>
          {steps?.map((step, i) => {
            const state =
              step.status === "done" ? undefined : (step.status ?? "running")
            return (
              <TraceLine key={i} status={state}>
                <TraceIcon>
                  <StatusIcon status={state} />
                </TraceIcon>
                <TraceTitle className="font-mono">{step.name}</TraceTitle>
              </TraceLine>
            )
          })}
        </Trace>
        {result && <p className="text-sm">{result}</p>}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
