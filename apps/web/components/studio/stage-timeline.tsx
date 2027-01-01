"use client"

import { useTranslation } from "react-i18next"
import { RotateCcw } from "lucide-react"
import { StatusBadge } from "@workspace/studio-web/assets/badges"
import { Badge } from "@workspace/ui/components/badge"
import type { Approval, PlanRow, StageState } from "@/lib/studio/types"
import { cn } from "@workspace/ui/lib/utils"
import { ApprovalChip, CopiedFrom, STAGE_ICON } from "./stage-state"
import { WaitingForYou } from "@workspace/studio-web/chat/waiting-for-you"

const duration = (seconds: number) =>
  seconds < 90 ? `${seconds}s` : `${Math.round(seconds / 60)} min`

/** Whether these stages all finished, gates included, so that a new version can keep them. */
const passed = (
  rows: PlanRow[],
  stages?: Record<string, StageState>,
  approvals: Approval[] = []
) =>
  rows.every((row) => {
    const status = stages?.[row.id]?.status
    const approved = approvals.some(
      (a) => a.stage_id === row.id && a.state === "approved"
    )
    return (
      row.optional ||
      status === "completed" ||
      (status === "awaiting-approval" && row.approval === "after" && approved)
    )
  })

/** The plan, stage by stage, with each stage's live state when there is one. */
export function StageTimeline({
  plan,
  stages,
  approvals = [],
  onOpenLog,
  onDecide,
  onRunFrom,
}: {
  plan: PlanRow[]
  stages?: Record<string, StageState>
  approvals?: Approval[]
  onOpenLog?: (stage: string) => void
  onDecide?: (stageId: string, approve: boolean) => void
  /** Run a new version from this stage, keeping the ones before it. */
  onRunFrom?: (row: PlanRow) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <ol className="grid gap-1">
      {plan.map((row, i) => {
        const st = stages?.[row.id]
        const status = st?.status ?? (row.skip_reason ? "skipped" : "pending")
        const gate = row.approval
          ? approvals.find((a) => a.stage_id === row.id)
          : null
        return (
          <li
            key={row.id}
            className="grid grid-cols-[auto_1fr_auto] items-start gap-3 rounded-md px-2 py-1.5 hover:bg-accent/40"
          >
            <span className="pt-0.5">{STAGE_ICON[status]}</span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-medium">{row.title}</span>
                <span className="font-mono text-xs text-muted-foreground">
                  {row.provider_name ?? row.provider}
                  {row.provider_version ? ` ${row.provider_version}` : ""}
                </span>
                {row.optional && (
                  <Badge variant="outline" className="text-[10px]">
                    {t("panels.optional")}
                  </Badge>
                )}
                {row.marks && (
                  <Badge
                    variant="outline"
                    className="text-[10px] text-muted-foreground"
                  >
                    → {row.marks}
                  </Badge>
                )}
                <CopiedFrom state={st} />
                {row.approval && gate && (
                  <ApprovalChip state={gate.state} when={row.approval} />
                )}
                {row.approval && !gate && (
                  <Badge
                    variant="outline"
                    className="text-[10px] text-muted-foreground"
                  >
                    {t(
                      row.approval === "before"
                        ? "panels.asksApprovalBefore"
                        : "panels.asksApprovalAfter"
                    )}
                  </Badge>
                )}
              </div>
              {st?.status === "running" && st.waiting && (
                <WaitingForYou chat={st.waiting.chat} />
              )}
              {(st?.error || st?.reason || row.skip_reason) && (
                <p
                  className={cn(
                    "mt-0.5 text-xs",
                    st?.error
                      ? "text-red-600 dark:text-red-300"
                      : "text-muted-foreground"
                  )}
                >
                  {st?.error ?? st?.reason ?? row.skip_reason}
                </p>
              )}
              {row.assessment && row.assessment.level !== "suitable" && !st && (
                <p className="mt-0.5 text-xs text-amber-600 dark:text-amber-300">
                  {row.assessment.reasons.join("; ")}
                </p>
              )}
              {row.approval && gate && gate.note && (
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {t("panels.note", { note: gate.note })}
                </p>
              )}
            </div>
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              {st?.seconds !== undefined && <span>{st.seconds}s</span>}
              {!st && row.usual_s ? (
                <span>
                  {t("panels.usually", { time: duration(row.usual_s) })}
                </span>
              ) : null}
              {(st?.attempts ?? 0) > 1 && (
                <span>{t("panels.tries", { count: st?.attempts })}</span>
              )}
              {st?.log && onOpenLog && (
                <button
                  type="button"
                  className="underline-offset-2 hover:underline"
                  onClick={() => onOpenLog(row.id)}
                >
                  {t("panels.log")}
                </button>
              )}
              {st && <StatusBadge status={st.status} />}
              {onRunFrom &&
                i > 0 &&
                passed(plan.slice(0, i), stages, approvals) && (
                  <button
                    type="button"
                    className="rounded p-1 hover:bg-accent hover:text-foreground"
                    aria-label={t("panels.runFromHere")}
                    title={t("panels.runFromHere")}
                    onClick={() => onRunFrom(row)}
                  >
                    <RotateCcw className="size-3.5" />
                  </button>
                )}
              {gate && gate.state === "pending" && onDecide && (
                <>
                  <button
                    type="button"
                    className="text-[10px] underline underline-offset-2 hover:text-emerald-400"
                    onClick={() => onDecide(row.id, true)}
                  >
                    {t("panels.approve")}
                  </button>
                  <button
                    type="button"
                    className="ml-1 text-[10px] underline underline-offset-2 hover:text-red-400"
                    onClick={() => onDecide(row.id, false)}
                  >
                    {t("panels.reject")}
                  </button>
                </>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
