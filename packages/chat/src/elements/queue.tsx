"use client"

import { useTranslation } from "react-i18next"
import { ListChecksIcon, ListTodoIcon } from "lucide-react"

import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import { StepLine } from "@workspace/chat/elements/plan"
import type { PlanStep } from "@workspace/chat/types"

/** A to-do list: what is left, and what is done. A step moves over when it is finished. */
export function Queue({ steps, live }: { steps: PlanStep[]; live: boolean }) {
  const { t } = useTranslation("assistant")
  const done = steps.filter(
    (s) => s.status === "completed" || s.status === "cancelled"
  )
  const left = steps.filter((s) => !done.includes(s))
  return (
    <Trace>
      {[
        { key: "todo" as const, list: left, icon: ListTodoIcon },
        { key: "done" as const, list: done, icon: ListChecksIcon },
      ].map(
        ({ key, list, icon: Icon }) =>
          list.length > 0 && (
            <TraceCollapsible key={key} defaultOpen>
              <TraceCollapsibleTrigger>
                <TraceLine>
                  <TraceIcon>
                    <Icon />
                  </TraceIcon>
                  <TraceTitle>
                    {t(`todo.${key}`, { count: list.length })}
                  </TraceTitle>
                </TraceLine>
              </TraceCollapsibleTrigger>
              <TraceCollapsibleContent>
                <Trace>
                  {list.map((step) => (
                    <StepLine key={step.id} step={step} live={live} />
                  ))}
                </Trace>
              </TraceCollapsibleContent>
            </TraceCollapsible>
          )
      )}
    </Trace>
  )
}
