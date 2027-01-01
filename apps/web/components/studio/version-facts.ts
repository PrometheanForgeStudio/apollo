import { useMemo } from "react"
import { useTranslation } from "react-i18next"

import { studio, versionUrl } from "@workspace/studio-web/api"
import type { VersionFacts } from "@workspace/studio-web/history/history-feed"
import type { ValidationReport, VersionRecord } from "@/lib/studio/types"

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

/** What a version of a model is measured by: triangles, height, checks and a picture. */
export function useModelFacts(): VersionFacts<Facts> {
  const { t } = useTranslation("studio")
  return useMemo(
    () => ({
      read: factsOf,
      describe: (now, then) => ({
        picture: now.picture,
        line:
          [
            now.triangles !== undefined
              ? `${t("historyFeed.triangles", { count: now.triangles, value: now.triangles.toLocaleString() })}${delta(now.triangles, then?.triangles)}`
              : "",
            now.height !== undefined
              ? `${t("historyFeed.high", { height: now.height.toFixed(3) })}${delta(now.height, then?.height, 3)}`
              : "",
            now.checks
              ? ` · ${t(
                  now.checks.passed
                    ? "historyFeed.checksPassed"
                    : "historyFeed.checksFailed",
                  { count: now.checks.count }
                )}`
              : "",
          ].join("") || undefined,
      }),
    }),
    [t]
  )
}
