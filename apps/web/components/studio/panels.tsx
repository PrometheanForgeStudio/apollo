"use client"

import { useTranslation } from "react-i18next"
import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  Cpu,
  HardDrive,
  Loader2,
  MemoryStick,
  MinusCircle,
  RotateCcw,
  XCircle,
} from "lucide-react"
import {
  Table,
  TableBody,
  TableCell,
  TableRow,
} from "@workspace/ui/components/table"
import { StatusBadge } from "./badges"
import { Badge } from "@workspace/ui/components/badge"
import type {
  Approval,
  Hardware,
  LicenceSummary,
  PlanRow,
  StageState,
  ValidationCheck,
  ValidationReport,
} from "@/lib/studio/types"
import { cn } from "@workspace/ui/lib/utils"

export function HardwareSummary({
  hw,
  className,
}: {
  hw: Hardware
  className?: string
}) {
  const { t } = useTranslation("studio")
  const gpus = hw.accelerators.map(
    (a) => `${a.name}${a.memory_gb ? ` · ${a.memory_gb} GB` : ""}`
  )
  return (
    <div className={cn("grid gap-2 text-sm", className)}>
      <div className="flex items-center gap-2">
        <Cpu className="size-4 text-muted-foreground" />
        {hw.cpu} · {t("panels.cores", { count: hw.cpu_count })} · {hw.os}{" "}
        {hw.os_version} ({hw.arch})
      </div>
      <div className="flex items-center gap-2">
        <MemoryStick className="size-4 text-muted-foreground" />
        {t(hw.unified_memory ? "panels.unifiedMemory" : "panels.ram", {
          size: hw.memory_gb ?? "?",
        })}
        {hw.gpu_memory_gb ? (
          <span className="text-muted-foreground">
            {t("panels.gpuMemory", { size: hw.gpu_memory_gb })}
          </span>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs text-muted-foreground">
          {t("panels.accelerators")}
        </span>
        {hw.accelerator_kinds.map((k) => (
          <Badge key={k} variant="outline" className="uppercase">
            {k}
          </Badge>
        ))}
        {gpus.length > 0 && (
          <span className="text-xs text-muted-foreground">
            {gpus.join(", ")}
          </span>
        )}
      </div>
      <div className="flex items-center gap-2">
        <HardDrive className="size-4 text-muted-foreground" />
        {t("panels.diskFree", { size: hw.disk_free_gb ?? "?" })}
      </div>
      {hw.notes.map((n) => (
        <p key={n} className="text-xs text-amber-600 dark:text-amber-300">
          {n}
        </p>
      ))}
    </div>
  )
}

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

export function ApprovalChip({
  state,
  when,
}: {
  state: "pending" | "approved" | "rejected"
  when: "before" | "after"
}) {
  const { t } = useTranslation("studio")
  const cls = {
    pending: "border-amber-500/40 text-amber-600 dark:text-amber-400",
    approved: "border-emerald-500/40 text-emerald-600 dark:text-emerald-400",
    rejected: "border-destructive/40 text-red-600 dark:text-red-400",
  }[state]
  const label =
    state === "pending"
      ? t(when === "before" ? "panels.awaitingBefore" : "panels.awaitingAfter")
      : state === "approved"
        ? t("panels.approved")
        : t("panels.rejected")
  return (
    <Badge
      variant="outline"
      className={cn("text-[10px]", cls)}
      title={t(when === "before" ? "panels.gateBefore" : "panels.gateAfter")}
    >
      {label}
    </Badge>
  )
}

function show(v: unknown): string {
  if (v === null || v === undefined) return ""
  if (typeof v === "number") return String(Math.round(v * 10000) / 10000)
  if (typeof v === "string") return v
  return JSON.stringify(v)
}

const CHECK_ICON = (c: ValidationCheck) =>
  c.status === "skip" ? (
    <MinusCircle className="size-4 text-stone-600 dark:text-stone-400" />
  ) : c.status === "pass" ? (
    <CheckCircle2 className="size-4 text-emerald-600 dark:text-emerald-400" />
  ) : c.severity === "error" ? (
    <XCircle className="size-4 text-red-600 dark:text-red-400" />
  ) : (
    <AlertTriangle className="size-4 text-amber-600 dark:text-amber-400" />
  )

/** The checks that only the asset's target adds, by the target they belong to. */
const TARGET_CHECKS = {
  mobile: ["mobile.triangles", "mobile.textures"],
  web: ["texture.web", "web.compression"],
}

/** One answer for what the asset has to run on. Advice: it blocks nothing. */
function TargetVerdict({ report }: { report: ValidationReport }) {
  const { t } = useTranslation("studio")
  return Object.entries(TARGET_CHECKS).map(([target, ids]) => {
    const checks = report.checks.filter((c) => ids.includes(c.id))
    if (!checks.length) return null
    const over = checks.filter((c) => c.status === "fail")
    return (
      <div
        key={target}
        className={cn(
          "rounded-md border p-2 text-sm",
          over.length
            ? "border-amber-500/40 bg-amber-500/10"
            : "border-emerald-500/40 bg-emerald-500/10"
        )}
      >
        <div className="font-medium">
          {t(over.length ? "panels.overTarget" : "panels.withinTarget", {
            target,
          })}
        </div>
        {over.length ? (
          <ul className="list-disc pl-4 text-xs text-muted-foreground">
            {over.map((c) => (
              <li key={c.id}>
                {c.label}: {show(c.measured)}
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    )
  })
}

/** Errors first, then warnings, then measurements: hard failures are never mixed with advice. */
export function ValidationTable({ report }: { report: ValidationReport }) {
  const { t } = useTranslation("studio")
  const order = { error: 0, warning: 1, info: 2 } as const
  const rows = [...report.checks].sort(
    (a, b) =>
      (a.status === "fail" ? 0 : 1) - (b.status === "fail" ? 0 : 1) ||
      order[a.severity] - order[b.severity]
  )
  return (
    <div className="grid gap-2">
      <TargetVerdict report={report} />
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge
          variant="outline"
          className={
            report.passed
              ? "border-emerald-500/40 text-emerald-600 dark:text-emerald-300"
              : "border-destructive/40 text-red-600 dark:text-red-300"
          }
        >
          {t(report.passed ? "panels.passed" : "panels.failed")} ·{" "}
          {report.profile}
        </Badge>
        <span className="text-red-600 dark:text-red-300">
          {t("panels.errors", { count: report.counts.error })}
        </span>
        <span className="text-amber-600 dark:text-amber-300">
          {t("panels.warnings", { count: report.counts.warning })}
        </span>
        <span className="text-muted-foreground">
          {t("panels.measurements", { count: report.counts.info })} ·{" "}
          {t("panels.skipped", { count: report.counts.skipped })}
        </span>
      </div>
      <Table>
        <TableBody>
          {rows.map((c) => (
            <TableRow
              key={c.id}
              className="border-t border-border/50 align-top"
            >
              <TableCell className="w-6 py-1.5">{CHECK_ICON(c)}</TableCell>
              <TableCell className="py-1.5 pr-3 whitespace-normal">
                <div>{c.label}</div>
                {c.message && (
                  <div className="text-xs text-muted-foreground">
                    {c.message}
                  </div>
                )}
              </TableCell>
              <TableCell className="py-1.5 pr-3 font-mono text-xs break-all whitespace-normal">
                {show(c.measured)}
              </TableCell>
              <TableCell className="py-1.5 font-mono text-xs break-all whitespace-normal text-muted-foreground">
                {show(c.expected)}
              </TableCell>
              <TableCell className="py-1.5 pl-2 text-right text-[10px] text-muted-foreground uppercase">
                {c.severity}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

export function LicencePanel({ licence }: { licence: LicenceSummary }) {
  const { t } = useTranslation("studio")
  return (
    <div className="grid gap-3 text-sm">
      {licence.conditions.length > 0 && (
        <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-2 text-xs text-amber-700 dark:text-amber-200">
          <div className="font-medium">{t("panels.conditions")}</div>
          <ul className="list-disc pl-4">
            {licence.conditions.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="grid gap-2">
        {licence.components.map((c) => (
          <div key={c.component} className="rounded-md border p-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{c.component}</span>
              <Badge variant="outline" className="text-[10px]">
                {c.classification}
              </Badge>
            </div>
            <div className="mt-1 grid gap-0.5 text-xs text-muted-foreground">
              {c.code_licence && (
                <span>{t("panels.code", { licence: c.code_licence })}</span>
              )}
              {c.weights_licence && (
                <span>
                  {t("panels.weights", { licence: c.weights_licence })}
                </span>
              )}
              {c.output_terms && (
                <span>{t("panels.output", { terms: c.output_terms })}</span>
              )}
              {c.source_url && (
                <a
                  className="truncate underline-offset-2 hover:underline"
                  href={c.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {c.source_url}
                </a>
              )}
              <span>
                {c.verified_on
                  ? t("panels.verified", { date: c.verified_on })
                  : t("panels.notVerified")}
              </span>
            </div>
          </div>
        ))}
        {licence.components.length === 0 && (
          <p className="text-xs text-muted-foreground">
            {t("panels.noLicences")}
          </p>
        )}
      </div>
      <p className="text-[11px] text-muted-foreground">
        {t("panels.licenceDisclaimer")}
      </p>
    </div>
  )
}
