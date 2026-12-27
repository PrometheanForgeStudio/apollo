"use client"

import { useTranslation } from "react-i18next"
import { RouteIcon } from "lucide-react"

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

import { TodoQueue } from "@/components/assistant/todo"
import type { PlanStep } from "@/components/assistant/use-chat"

/** The steps decided on, how far they have got, and what is left and done. */
export function Plan({
  steps,
  live,
  title,
}: {
  steps: PlanStep[]
  live: boolean
  title?: string
}) {
  const { t } = useTranslation("assistant")
  const done = steps.filter((s) => s.status === "completed").length
  return (
    <Trace>
      <TraceCollapsible defaultOpen={done < steps.length}>
        <TraceCollapsibleTrigger>
          <TraceLine
            status={live && done < steps.length ? "running" : undefined}
          >
            <TraceIcon>
              <RouteIcon />
            </TraceIcon>
            <TraceTitle>{title || t("plan")}</TraceTitle>
            <TraceDescription>
              {t("planDone", { done, total: steps.length })}
            </TraceDescription>
          </TraceLine>
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent>
          <div className="max-h-48 overflow-y-auto">
            <TodoQueue steps={steps} live={live} />
          </div>
        </TraceCollapsibleContent>
      </TraceCollapsible>
    </Trace>
  )
}
