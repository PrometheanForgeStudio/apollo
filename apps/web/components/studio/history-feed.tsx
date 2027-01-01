"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

import { currentLocale } from "@/lib/i18n"
import { studio, versionUrl } from "@workspace/studio-web/api"
import type {
  AssetDetail,
  Note,
  ValidationReport,
  VersionRecord,
} from "@/lib/studio/types"
import { parseServerTime } from "@workspace/app-shell/lib/time"
import { Muted } from "@workspace/studio-web/ui"

type Facts = {
  triangles?: number
  height?: number
  checks?: { passed: boolean; count: number }
  picture?: string
}

async function factsOf(asset: string, version: string): Promise<Facts> {
  const record = await studio<VersionRecord>(
    `/assets/${asset}/versions/${version}`
  )
  const picture = Object.values(record.artifacts).find(
    (a) => a.stage === "preview" && a.kind.startsWith("image")
  )
  const facts: Facts = {
    picture: picture && versionUrl(asset, version, picture.path),
  }
  const path = record.validation?.report
  if (!path) return facts
  const response = await fetch(versionUrl(asset, version, path))
  if (!response.ok) return facts
  const report = (await response.json()) as ValidationReport
  const measured = (id: string) =>
    report.checks.find((c) => c.id === id)?.measured
  const size = measured("info.size") as number[] | undefined
  return {
    ...facts,
    triangles: measured("mesh.triangles") as number | undefined,
    height: size?.[1],
    checks: {
      passed: report.passed,
      count: report.passed ? report.counts.warning : report.counts.error,
    },
  }
}

const delta = (now?: number, then?: number, digits = 0) =>
  now === undefined || then === undefined || now === then
    ? ""
    : ` (${now > then ? "+" : ""}${(now - then).toLocaleString(undefined, { maximumFractionDigits: digits })})`

/** Every version, newest first: what made it, what changed in size, and what was said. */
export function HistoryFeed({
  asset,
  versions,
  notes,
  onOpen,
}: {
  asset: string
  versions: AssetDetail["versions_detail"]
  notes: Note[]
  onOpen: (version: string) => void
}) {
  const { t } = useTranslation("studio")
  const [facts, setFacts] = React.useState<Record<string, Facts>>({})
  // Told by name, so the page's polling does not read every version again.
  const finished = versions
    .filter((v) => v.status !== "running")
    .map((v) => v.version)
    .join(",")
  React.useEffect(() => {
    let cancelled = false
    for (const version of finished.split(",").filter(Boolean))
      factsOf(asset, version)
        .then((f) => {
          if (!cancelled) setFacts((all) => ({ ...all, [version]: f }))
        })
        .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [asset, finished])

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("historyFeed.title")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3">
        {versions.length ? null : <Muted>{t("historyFeed.empty")}</Muted>}
        {[...versions].reverse().map((v) => {
          const now = facts[v.version]
          const then = v.parent ? facts[v.parent] : undefined
          const said = notes.flatMap((n) => [
            ...(n.version === v.version
              ? [t("historyFeed.written", { id: n.id, text: n.text })]
              : []),
            ...(n.changed_in === v.version
              ? [
                  t("historyFeed.answers", { id: n.id, text: n.text }),
                  ...n.replies.map((r) => `${r.by}: ${r.text}`),
                ]
              : []),
          ])
          return (
            <div key={v.version} className="grid gap-1 border-l-2 pl-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => onOpen(v.version)}
                >
                  {v.version}
                </Button>
                <span className="text-xs text-muted-foreground">
                  {v.pipeline}
                  {v.parent
                    ? t("historyFeed.from", { parent: v.parent })
                    : ""}{" "}
                  ·{" "}
                  {parseServerTime(v.created_at).toLocaleString(
                    currentLocale()
                  )}{" "}
                  · {v.status}
                </span>
              </div>
              {now?.triangles !== undefined || now?.checks ? (
                <p className="font-mono text-xs">
                  {now.triangles !== undefined
                    ? `${t("historyFeed.triangles", { count: now.triangles, value: now.triangles.toLocaleString() })}${delta(now.triangles, then?.triangles)}`
                    : ""}
                  {now.height !== undefined
                    ? `${t("historyFeed.high", { height: now.height.toFixed(3) })}${delta(now.height, then?.height, 3)}`
                    : ""}
                  {now.checks
                    ? ` · ${t(
                        now.checks.passed
                          ? "historyFeed.checksPassed"
                          : "historyFeed.checksFailed",
                        { count: now.checks.count }
                      )}`
                    : ""}
                </p>
              ) : null}
              {v.error ? (
                <p className="text-xs text-destructive">{v.error}</p>
              ) : null}
              {now?.picture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={now.picture}
                  alt={`${v.version}`}
                  className="checker max-h-28 w-fit rounded-md"
                />
              ) : null}
              {said.map((line, i) => (
                <p key={i} className="text-xs whitespace-pre-wrap">
                  {line}
                </p>
              ))}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
