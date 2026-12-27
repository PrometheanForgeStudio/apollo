"use client"

import { useTranslation } from "react-i18next"
import {
  CircleCheckIcon,
  CircleDotIcon,
  CircleIcon,
  CircleSlashIcon,
  OctagonAlertIcon,
  RouteIcon,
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

import type { PlanStep } from "@workspace/chat/types"

const ICONS = {
  pending: CircleIcon,
  in_progress: CircleDotIcon,
  completed: CircleCheckIcon,
  cancelled: CircleSlashIcon,
  blocked: OctagonAlertIcon,
}

/** One step of a plan or a to-do list. */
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

/** The steps decided on, and how far they have got. */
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
          <Trace className="max-h-48 overflow-y-auto">
            {steps.map((step) => (
              <StepLine key={step.id} step={step} live={live} />
            ))}
          </Trace>
        </TraceCollapsibleContent>
      </TraceCollapsible>
    </Trace>
  )
}
