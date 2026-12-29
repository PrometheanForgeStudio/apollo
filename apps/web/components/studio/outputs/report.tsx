"use client"

import type * as React from "react"
import { useTranslation } from "react-i18next"

import { Muted } from "@/components/studio/common"
import type { Kind } from "./types"

type UvReport = { object: string; status: string; notes: string[] }[]
type PrintReport = {
  verdict: string
  dims_mm: number[]
  fails: string[]
  warnings: string[]
  parts?: number
  closed_parts?: number
}
type FidelityReport = {
  iou: number
  tris: number
  gaps: string[]
  face?: { iou?: number }
}
type GltfReport = {
  errors: number
  warnings: number
  issues: { severity: string; code: string; message: string; at: string }[]
}

function UvView({ report }: { report: unknown }) {
  return (
    <ul className="grid gap-1 text-sm">
      {(report as UvReport).map((o) => (
        <li key={o.object}>
          <b>{o.object}</b>: {o.status}
          {o.notes.length ? ` — ${o.notes.join("; ")}` : ""}
        </li>
      ))}
    </ul>
  )
}

function GltfView({ report }: { report: unknown }) {
  const { t } = useTranslation("studio")
  const r = report as GltfReport
  return (
    <div className="grid gap-1 text-sm">
      <p>
        <b>
          {t("outputsPanel.gltfCounts", {
            errors: r.errors,
            warnings: r.warnings,
          })}
        </b>
      </p>
      {r.issues.map((issue) => (
        <p
          key={`${issue.code}-${issue.at}`}
          className={
            issue.severity === "error"
              ? "text-destructive"
              : "text-muted-foreground"
          }
        >
          {issue.message} <code>{issue.at}</code>
        </p>
      ))}
    </div>
  )
}

function PrintView({ report }: { report: unknown }) {
  const { t } = useTranslation("studio")
  const r = report as PrintReport
  return (
    <div className="grid gap-1 text-sm">
      <p>
        <b>{r.verdict}</b> · {r.dims_mm.join(" × ")} mm
        {r.parts
          ? ` · ${t("outputsPanel.partsClosed", { parts: r.parts, closed: r.closed_parts })}`
          : ""}
      </p>
      {r.fails.map((line) => (
        <p key={line} className="text-destructive">
          {t("outputsPanel.fails", { line })}
        </p>
      ))}
      {r.warnings.map((line) => (
        <p key={line} className="text-muted-foreground">
          {line}
        </p>
      ))}
    </div>
  )
}

function FidelityView({ report }: { report: unknown }) {
  const { t } = useTranslation("studio")
  const r = report as FidelityReport
  return (
    <div className="grid gap-1 text-sm">
      <p>
        <b>
          {t("outputsPanel.outlineMatch", {
            percent: Math.round(r.iou * 100),
          })}
        </b>
        {r.face?.iou === undefined
          ? ""
          : ` · ${t("outputsPanel.details", { percent: Math.round(r.face.iou * 100) })}`}
      </p>
      <Muted>{t("outputsPanel.gapsIntro")}</Muted>
      {r.gaps.length ? (
        <ul className="grid list-disc gap-1 pl-5">
          {r.gaps.slice(0, 12).map((gap) => (
            <li key={gap}>{gap}</li>
          ))}
        </ul>
      ) : (
        <p>{t("outputsPanel.noGaps")}</p>
      )}
    </div>
  )
}

/** How each check's report reads. A check without one only shows pictures. */
const VIEWS: Partial<Record<Kind, React.ComponentType<{ report: unknown }>>> = {
  uv: UvView,
  gltf: GltfView,
  print: PrintView,
  fidelity: FidelityView,
}

export function Report({ kind, report }: { kind: Kind; report: unknown }) {
  const View = VIEWS[kind]
  return View ? <View report={report} /> : null
}
