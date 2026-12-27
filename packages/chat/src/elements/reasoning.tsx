"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import {
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

/** The model's thinking: open while it streams, closed when it is done. */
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
  const line = (
    <TraceLine status={live ? "running" : undefined}>
      <TraceTitle>
        {seconds
          ? t("thoughtFor", { seconds })
          : t(live ? "thinking" : "thought")}
      </TraceTitle>
    </TraceLine>
  )
  if (!text) return line
  return (
    <TraceCollapsible open={open ?? live} onOpenChange={setOpen}>
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="max-h-60 overflow-auto whitespace-pre-wrap">
        {text}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
