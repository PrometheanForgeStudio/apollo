"use client"

import { useTranslation } from "react-i18next"
import {
  CircleCheckIcon,
  CircleDashedIcon,
  CircleDotIcon,
  CircleSlashIcon,
  ListChecksIcon,
  ListTodoIcon,
  OctagonAlertIcon,
} from "lucide-react"

import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import type { PlanStep } from "@/components/assistant/use-chat"

const ICONS = {
  pending: CircleDashedIcon,
  in_progress: CircleDotIcon,
  completed: CircleCheckIcon,
  cancelled: CircleSlashIcon,
  blocked: OctagonAlertIcon,
}

export function StepLine({ step, live }: { step: PlanStep; live: boolean }) {
  const { t } = useTranslation("assistant")
  const Icon = ICONS[step.status]
  return (
    <TraceLine
      status={
        step.status === "pending"
          ? "pending"
          : step.status === "blocked"
            ? "error"
            : step.status === "in_progress" && live
              ? "running"
              : undefined
      }
    >
      <TraceIcon>
        <Icon />
      </TraceIcon>
      <span className="sr-only">{t(`planStatus.${step.status}`)}</span>
      <TraceTitle
        className={step.status === "cancelled" ? "line-through" : undefined}
      >
        {step.content}
      </TraceTitle>
    </TraceLine>
  )
}

/** A to-do list: what is left, and what is done. A step moves over when it is finished. */
export function TodoQueue({
  steps,
  live,
}: {
  steps: PlanStep[]
  live: boolean
}) {
  const { t } = useTranslation("assistant")
  const done = steps.filter(
    (s) => s.status === "completed" || s.status === "cancelled"
  )
  const left = steps.filter((s) => !done.includes(s))
  return (
    <Trace>
      {[
        { key: "todo", list: left, icon: ListTodoIcon, open: true },
        { key: "done", list: done, icon: ListChecksIcon, open: !left.length },
      ].map(
        ({ key, list, icon: Icon, open }) =>
          list.length > 0 && (
            <TraceCollapsible key={key} defaultOpen={open}>
              <TraceCollapsibleTrigger>
                <TraceLine>
                  <TraceIcon>
                    <Icon />
                  </TraceIcon>
                  <TraceTitle>
                    {t(`todo.${key as "todo" | "done"}`, {
                      count: list.length,
                    })}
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
