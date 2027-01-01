"use client"

import type { TFunction } from "i18next"
import { useTranslation } from "react-i18next"

import { Progress } from "@workspace/ui/components/progress"
import { formatDuration } from "@workspace/app-shell/lib/format"
import { parseServerTime } from "@workspace/app-shell/lib/time"

import type { Run } from "../types/runs"

export function elapsed(run: Run): string {
  if (!run.started_at) return "—"
  const end = run.ended_at
    ? parseServerTime(run.ended_at).getTime()
    : Date.now()
  const seconds = Math.max(
    0,
    Math.round((end - parseServerTime(run.started_at).getTime()) / 1000)
  )
  return seconds < 60 ? `${seconds}s` : formatDuration(seconds)
}

function timeLeft(
  progress: NonNullable<Run["progress"]>,
  t: TFunction<"studio">
): string | null {
  const slow = progress.slow ? t("runView.slow") : null
  const seconds = progress.remaining_s
  if (seconds === null || seconds === undefined)
    return (
      slow ??
      (progress.remaining
        ? t("runView.remaining", { remaining: progress.remaining })
        : null)
    )
  const time = seconds < 60 ? t("runView.aMinute") : formatDuration(seconds)
  const bound = progress.at_least
    ? "runView.atLeast"
    : seconds < 60
      ? "runView.lessThan"
      : "runView.about"
  const estimate = t(bound, { time })
  const left = progress.until_approval
    ? t("runView.untilApproval", { estimate })
    : estimate
  return slow ? `${slow}, ${left}` : left
}

export function RunProgress({
  run,
  className = "w-56",
}: {
  run: Run
  className?: string
}) {
  const { t } = useTranslation("studio")
  if (run.queue_position)
    return (
      <span className="text-xs text-muted-foreground">
        {t("runView.inLine", { position: run.queue_position })}
      </span>
    )
  const progress = run.status === "running" ? run.progress : null
  if (!progress) return null
  const under = [progress.detail, timeLeft(progress, t)].filter(Boolean)
  return (
    <div className={`grid gap-1 ${className}`}>
      {progress.fraction !== null ? (
        <Progress value={Math.round(progress.fraction * 100)} />
      ) : null}
      <span className="truncate text-[11px] text-muted-foreground">
        {progress.label}
      </span>
      {under.length ? (
        <span className="text-[11px] whitespace-normal text-muted-foreground">
          {under.join(" · ")}
        </span>
      ) : null}
    </div>
  )
}
