"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Muted, done, failed } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"

type Report = {
  folder: string
  passed: boolean
  models: {
    name: string
    triangles: number
    size_studs: number[] | null
    checks: { level: "pass" | "warn" | "fail" | "note"; text: string }[]
  }[]
}

const TONE = {
  pass: "text-muted-foreground",
  note: "",
  warn: "text-amber-600 dark:text-amber-300",
  fail: "text-destructive",
}

export function RobloxExport({
  asset,
  version,
  to,
}: {
  asset: string
  version: string
  to: string
}) {
  const { t } = useTranslation("studio")
  const [height, setHeight] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const [report, setReport] = React.useState<Report | null>(null)

  async function write() {
    setBusy(true)
    setReport(null)
    try {
      const body = { version, to, height_studs: height ? Number(height) : null }
      const out = await studio<Report>(`/assets/${asset}/roblox`, {
        method: "POST",
        body,
      })
      setReport(out)
      done(t("robloxExport.written"), out.folder)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-1.5">
      <Muted>{t("robloxExport.description")}</Muted>
      <div className="flex flex-wrap gap-2">
        <Input
          type="number"
          min={0.05}
          max={2048}
          step="any"
          value={height}
          onChange={(e) => setHeight(e.target.value)}
          placeholder={t("robloxExport.heightPlaceholder")}
          aria-label={t("robloxExport.heightLabel")}
          className="w-56"
        />
        <Button variant="outline" onClick={write} disabled={!to || busy}>
          {busy ? t("robloxExport.exporting") : t("robloxExport.export")}
        </Button>
      </div>
      {report?.models.map((model) => (
        <div key={model.name} className="rounded-lg bg-muted/40 p-3 text-xs">
          <p className="font-medium">
            {t("robloxExport.triangles", {
              name: model.name,
              triangles: model.triangles.toLocaleString(),
            })}
            {model.size_studs
              ? `, ${t("robloxExport.studs", { size: model.size_studs.join(" × ") })}`
              : ""}
          </p>
          {model.checks.map((check) => (
            <p key={check.text} className={TONE[check.level]}>
              {check.level}: {check.text}
            </p>
          ))}
        </div>
      ))}
    </div>
  )
}
