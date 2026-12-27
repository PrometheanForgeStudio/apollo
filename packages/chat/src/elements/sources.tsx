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

import type { Source } from "@workspace/chat/types"

export function SourceLinks({ sources }: { sources: Source[] }) {
  const { t } = useTranslation("assistant")
  return (
    <Trace>
      {sources.map((source) => (
        <a key={source.url} href={source.url} target="_blank" rel="noreferrer">
          <TraceLine>
            <TraceTitle>
              {source.title ?? new URL(source.url).hostname}
              <span className="sr-only"> {t("newTab")}</span>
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

/** The links used for a reply. */
export function Sources({ sources }: { sources: Source[] }) {
  const { t } = useTranslation("assistant")
  if (!sources.length) return null
  return (
    <Trace>
      <TraceCollapsible>
        <TraceCollapsibleTrigger>
          <TraceLine>
            <TraceIcon>
              <GlobeIcon />
            </TraceIcon>
            <TraceTitle>{t("sources", { count: sources.length })}</TraceTitle>
          </TraceLine>
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent>
          <SourceLinks sources={sources} />
        </TraceCollapsibleContent>
      </TraceCollapsible>
    </Trace>
  )
}
