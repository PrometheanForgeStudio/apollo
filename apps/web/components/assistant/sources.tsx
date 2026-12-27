"use client"

import { useTranslation } from "react-i18next"
import { ArrowUpRightIcon, GlobeIcon } from "lucide-react"

import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import type { ChatPart } from "@/components/assistant/use-chat"

type Source = NonNullable<ChatPart["sources"]>[number]

export function SourceLinks({ sources }: { sources: Source[] }) {
  return (
    <Trace>
      {sources.map((source) => (
        <a key={source.url} href={source.url} target="_blank" rel="noreferrer">
          <TraceLine>
            <TraceIcon>
              <GlobeIcon />
            </TraceIcon>
            <TraceTitle>
              {source.title ?? new URL(source.url).hostname}
            </TraceTitle>
            <TraceIcon>
              <ArrowUpRightIcon />
            </TraceIcon>
          </TraceLine>
        </a>
      ))}
    </Trace>
  )
}

/** The pages a reply used, under it. */
export function Sources({ parts }: { parts: ChatPart[] }) {
  const { t } = useTranslation("assistant")
  const found = new Map<string, Source>()
  for (const part of parts)
    for (const source of part.sources ?? []) found.set(source.url, source)
  if (!found.size) return null
  return (
    <Trace>
      <TraceCollapsible>
        <TraceCollapsibleTrigger>
          <TraceLine>
            <TraceIcon>
              <GlobeIcon />
            </TraceIcon>
            <TraceTitle>{t("sources", { count: found.size })}</TraceTitle>
          </TraceLine>
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent>
          <SourceLinks sources={[...found.values()]} />
        </TraceCollapsibleContent>
      </TraceCollapsible>
    </Trace>
  )
}
