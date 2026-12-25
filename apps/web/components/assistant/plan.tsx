"use client"

import { useTranslation } from "react-i18next"
import {
  CircleCheckIcon,
  CircleDashedIcon,
  CircleDotIcon,
  CircleSlashIcon,
  OctagonAlertIcon,
} from "lucide-react"

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"

import type { PlanStep } from "@/components/assistant/use-chat"

const ICONS = {
  pending: CircleDashedIcon,
  in_progress: CircleDotIcon,
  completed: CircleCheckIcon,
  cancelled: CircleSlashIcon,
  blocked: OctagonAlertIcon,
}

/** The assistant's checklist for the open chat. */
export function Plan({ steps }: { steps: PlanStep[] }) {
  const { t } = useTranslation("assistant")
  const done = steps.filter((s) => s.status === "completed").length
  return (
    <Collapsible defaultOpen className="rounded-xl border p-2 text-sm">
      <CollapsibleTrigger className="flex w-full items-center justify-between gap-2 text-left font-medium">
        {t("plan")}
        <span className="text-muted-foreground tabular-nums">
          {done}/{steps.length}
        </span>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <ol className="mt-2 flex max-h-40 flex-col gap-1 overflow-y-auto">
          {steps.map((step) => {
            const Icon = ICONS[step.status]
            return (
              <li key={step.id} className="flex items-start gap-2">
                <Icon
                  role="img"
                  aria-label={t(`planStatus.${step.status}`)}
                  className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                />
                <span
                  className={
                    step.status === "completed" || step.status === "cancelled"
                      ? "text-muted-foreground line-through"
                      : undefined
                  }
                >
                  {step.content}
                </span>
              </li>
            )
          })}
        </ol>
      </CollapsibleContent>
    </Collapsible>
  )
}
