"use client"

import { useTranslation } from "react-i18next"
import {
  CheckCircle2,
  CircleDashed,
  Loader2,
  MinusCircle,
  XCircle,
} from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import type { StageState } from "@/lib/studio/types"
import { cn } from "@workspace/ui/lib/utils"

export const STAGE_ICON = {
  pending: <CircleDashed className="size-4 text-muted-foreground" />,
  running: <Loader2 className="size-4 animate-spin text-primary" />,
  completed: (
    <CheckCircle2 className="size-4 text-emerald-600 dark:text-emerald-400" />
  ),
  failed: <XCircle className="size-4 text-red-600 dark:text-red-400" />,
  skipped: (
    <MinusCircle className="size-4 text-stone-600 dark:text-stone-400" />
  ),
  cancelled: <MinusCircle className="size-4 text-muted-foreground" />,
  "awaiting-approval": (
    <span className="flex size-4 items-center gap-0.5">
      <span className="relative flex h-3 w-3">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-amber-400 opacity-75"></span>
        <span className="relative inline-flex h-3 w-3 rounded-full bg-amber-500"></span>
      </span>
    </span>
  ),
  rejected: <XCircle className="size-4 text-red-600 dark:text-red-400" />,
}

/** Says that a stage's outputs were made in an earlier version. */
export function CopiedFrom({ state }: { state?: StageState }) {
  const { t } = useTranslation("studio")
  if (!state?.from) return null
  return (
    <Badge variant="secondary" className="text-[10px]">
      {t(state.cached ? "panels.fromCache" : "panels.keptFrom", {
        version: state.from,
      })}
    </Badge>
  )
}

export function ApprovalChip({
  state,
  when,
}: {
  state: "pending" | "approved" | "rejected"
  when: "before" | "after"
}) {
  const { t } = useTranslation("studio")
  const { colour, label } = APPROVALS[state]
  return (
    <Badge
      variant="outline"
      className={cn("text-[10px]", colour)}
      title={t(when === "before" ? "panels.gateBefore" : "panels.gateAfter")}
    >
      {t(label(when))}
    </Badge>
  )
}

const APPROVALS = {
  pending: {
    colour: "border-amber-500/40 text-amber-600 dark:text-amber-400",
    label: (when: "before" | "after") =>
      when === "before"
        ? ("panels.awaitingBefore" as const)
        : ("panels.awaitingAfter" as const),
  },
  approved: {
    colour: "border-emerald-500/40 text-emerald-600 dark:text-emerald-400",
    label: () => "panels.approved" as const,
  },
  rejected: {
    colour: "border-destructive/40 text-red-600 dark:text-red-400",
    label: () => "panels.rejected" as const,
  },
} as const
