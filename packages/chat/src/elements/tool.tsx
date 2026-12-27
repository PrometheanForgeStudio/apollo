"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import type { LucideIcon } from "lucide-react"

import {
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import { CodeViewer } from "@workspace/chat/code-viewer"
import { StatusIcon, type Status } from "@workspace/chat/elements/status-icon"

/** A tool call, from what it was given to what it gave back. */
export function Tool({
  name,
  note,
  status,
  icon,
  args,
  result,
  children,
}: {
  name: string
  note?: string
  status: Status
  /** Shown when the call ended well. */
  icon?: LucideIcon
  args: string
  result?: string | null
  /** Shown before the arguments. */
  children?: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <TraceLine status={status}>
          <TraceIcon>
            <StatusIcon status={status} done={icon} />
          </TraceIcon>
          <TraceTitle className="font-mono">{name}</TraceTitle>
          {note && <TraceDescription>{note}</TraceDescription>}
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        {children}
        <CodeViewer title={t("tool.arguments")} code={args} language="json" />
        {result != null && (
          <CodeViewer title={t("tool.result")} code={result} />
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
