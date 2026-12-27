"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BoxIcon,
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

import { StatusIcon } from "@workspace/chat/elements/status-icon"
import type { TaskKind } from "@workspace/chat/types"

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
  kind?: TaskKind
  note?: string
  running?: boolean
  failed?: boolean
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<boolean>()
  const status = running ? "running" : failed ? "error" : undefined
  return (
    <TraceCollapsible open={open ?? running ?? false} onOpenChange={setOpen}>
      <TraceCollapsibleTrigger>
        <TraceLine status={status}>
          <TraceIcon>
            <StatusIcon status={status} done={ICONS[kind]} />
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
