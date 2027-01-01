"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Spinner } from "@workspace/ui/components/spinner"
import { apiUrl } from "@workspace/studio-web/api"
import { Muted } from "@workspace/studio-web/ui"
import { PrintOptionsForm } from "./print-options"
import { Report } from "./report"
import { CHECKS } from "./types"
import type { Outputs } from "./use-outputs"

export function ChecksCard({
  version,
  outputs,
}: {
  version: string
  outputs: Outputs
}) {
  const { t } = useTranslation("studio")
  const { base, made, busy, results, print, setPrint, check } = outputs
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("outputsPanel.checksTitle")}</CardTitle>
        <CardDescription>
          {t("outputsPanel.checksDescription", { version })}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {CHECKS.map((kind) => {
          const result =
            results[kind] ??
            (made?.reports[kind]
              ? { ...made.reports[kind]!, at: 0 }
              : undefined)
          return (
            <div key={kind} className="grid gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!!busy}
                  onClick={() => check(kind)}
                >
                  {busy === kind ? <Spinner data-icon="inline-start" /> : null}
                  {t(`outputsPanel.checks.${kind}.label`)}
                </Button>
                <Muted>{t(`outputsPanel.checks.${kind}.about`)}</Muted>
              </div>
              {kind === "print" ? (
                <PrintOptionsForm print={print} setPrint={setPrint} />
              ) : null}
              {result ? <Report kind={kind} report={result.report} /> : null}
              {result?.images.length ? (
                <div className="grid gap-2 md:grid-cols-2">
                  {result.images.map((path) => {
                    const url = apiUrl(
                      `${base}/review?path=${encodeURIComponent(path)}&t=${result.at}`
                    )
                    return (
                      <a key={path} href={url} target="_blank">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={url} alt={path} className="rounded-md" />
                      </a>
                    )
                  })}
                </div>
              ) : null}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
