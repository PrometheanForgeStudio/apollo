"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { FileCodeIcon, LayersIcon, TerminalIcon } from "lucide-react"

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

import type { Traceback } from "@workspace/chat/types"

const internal = (frame: string) =>
  /site-packages|[\\/]lib[\\/]python/.test(frame)

/** A failed call and its stack frames: your own first, the libraries' folded away. */
export function StackTrace({
  trace,
  note,
  children,
}: {
  trace: Traceback
  note?: string
  children?: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const own = trace.frames.filter((f) => !internal(f))
  const library = trace.frames.filter(internal)
  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <TraceLine status="error">
          <TraceIcon>
            <TerminalIcon />
          </TraceIcon>
          <TraceTitle>{t("trace.failed", { error: trace.error })}</TraceTitle>
          {note && <TraceDescription>{note}</TraceDescription>}
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        <p className="font-mono text-xs break-all text-destructive">
          {trace.error}
        </p>
        <Trace>
          {own.map((frame, i) => (
            <TraceLine key={i}>
              <TraceIcon>
                <FileCodeIcon />
              </TraceIcon>
              <TraceTitle title={frame}>{frame}</TraceTitle>
            </TraceLine>
          ))}
          {library.length > 0 && (
            <TraceCollapsible>
              <TraceCollapsibleTrigger>
                <TraceLine>
                  <TraceIcon>
                    <LayersIcon />
                  </TraceIcon>
                  <TraceTitle>
                    {t("trace.frames", { count: library.length })}
                  </TraceTitle>
                </TraceLine>
              </TraceCollapsibleTrigger>
              <TraceCollapsibleContent>
                <ol className="flex flex-col gap-1 overflow-x-auto rounded-md bg-muted p-3 font-mono text-xs">
                  {library.map((frame, i) => (
                    <li key={i} className="whitespace-nowrap">
                      {frame}
                    </li>
                  ))}
                </ol>
              </TraceCollapsibleContent>
            </TraceCollapsible>
          )}
        </Trace>
        {children}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
