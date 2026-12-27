"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { TerminalIcon } from "lucide-react"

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

/** A command or script, with its output as it streams. */
export function Terminal({
  title,
  name,
  command,
  language,
  output,
  running,
  failed,
  note,
}: {
  title: string
  name?: string
  command?: string
  language?: string
  output: string | null
  running?: boolean
  failed?: boolean
  note?: string
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  return (
    // Open while it runs, so the output is seen as it comes.
    <TraceCollapsible open={open ?? running ?? false} onOpenChange={setOpen}>
      <TraceCollapsibleTrigger>
        <TraceLine status={running ? "running" : failed ? "error" : undefined}>
          <TraceIcon>
            <TerminalIcon />
          </TraceIcon>
          <TraceTitle className="font-mono">{title}</TraceTitle>
          {note && <TraceDescription>{note}</TraceDescription>}
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        {command && (
          <CodeViewer title={name} code={command} language={language} lines />
        )}
        {output !== null && (
          <CodeViewer title={t("tool.result")} code={output} />
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
