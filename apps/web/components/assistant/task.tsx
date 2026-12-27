"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BoxIcon,
  CircleAlertIcon,
  LoaderCircleIcon,
  MonitorIcon,
  PencilIcon,
  SearchIcon,
  WrenchIcon,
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

/** What kind of work a tool is, by its name. */
export function family(name: string) {
  const tool = name.replace(/^mcp__.+?__/, "")
  if (/blender/i.test(name)) return "blender"
  if (/^(list|show|read|view|get|inspect|check|search|plan|studio)_/.test(tool))
    return "look"
  if (
    /^(create|run|update|add|import|export|publish|make|propose|duplicate|reply|log|project)_/.test(
      tool
    )
  )
    return "change"
  if (/^(open|set|play|compare|present)/.test(tool)) return "page"
  return "other"
}

export type Family = ReturnType<typeof family>

const ICONS = {
  blender: BoxIcon,
  look: SearchIcon,
  change: PencilIcon,
  page: MonitorIcon,
  other: WrenchIcon,
}

/** A piece of work, its steps under what is being done and then what was done. */
export function Task({
  title,
  kind = "other",
  note,
  running,
  failed,
  children,
}: {
  title?: string
  kind?: Family
  note?: string
  running?: boolean
  failed?: boolean
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  const Icon = running
    ? LoaderCircleIcon
    : failed
      ? CircleAlertIcon
      : ICONS[kind]
  return (
    <TraceCollapsible open={open ?? running ?? false} onOpenChange={setOpen}>
      <TraceCollapsibleTrigger>
        <TraceLine status={running ? "running" : failed ? "error" : undefined}>
          <TraceIcon>
            <Icon className={running ? "animate-spin" : undefined} />
          </TraceIcon>
          <TraceTitle>
            {title || t(`task.${kind}.${running ? "running" : "done"}`)}
          </TraceTitle>
          {note && <TraceDescription>{note}</TraceDescription>}
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted>
        <Trace>{children}</Trace>
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
