"use client"

import { useTranslation } from "react-i18next"
import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from "lucide-react"
import {
  Table,
  TableBody,
  TableCell,
  TableRow,
} from "@workspace/ui/components/table"
import { Badge } from "@workspace/ui/components/badge"
import type { ValidationCheck, ValidationReport } from "@/lib/studio/types"
import { cn } from "@workspace/ui/lib/utils"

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
