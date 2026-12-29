"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import { Choice } from "@/components/studio/common"
import type { PrintOptions } from "./types"

export function PrintOptionsForm({
  print,
  setPrint,
}: {
  print: PrintOptions
  setPrint: (print: PrintOptions) => void
}) {
  const { t } = useTranslation("studio")
  const text = (key: "height_mm" | "parts" | "brim_mm", label: string) => (
    <div className="grid content-start gap-1.5">
      <Label htmlFor={`print-${key}`}>{label}</Label>
      <Input
        id={`print-${key}`}
        type="number"
        min="0"
        step="any"
        value={print[key]}
        onChange={(e) => setPrint({ ...print, [key]: e.target.value })}
      />
    </div>
  )
  const toggle = (key: "supports" | "slice", label: string) => (
    <div className="flex items-center gap-2">
      <Switch
        id={`print-${key}`}
        checked={print[key]}
        onCheckedChange={(on) => setPrint({ ...print, [key]: on })}
      />
      <Label htmlFor={`print-${key}`}>{label}</Label>
    </div>
  )

  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-muted-foreground">
        {t("outputsPanel.print.options")}
      </summary>
      <div className="grid gap-3 pt-2 sm:grid-cols-2">
        <div className="grid content-start gap-1.5">
          <Label htmlFor="print-process">
            {t("outputsPanel.print.printer")}
          </Label>
          <Choice
            id="print-process"
            value={print.process}
            choices={[
              {
                value: "fdm",
                label: t("outputsPanel.print.fdm"),
              },
              {
                value: "resin",
                label: t("outputsPanel.print.resin"),
              },
            ]}
            onChange={(process) => setPrint({ ...print, process })}
          />
        </div>
        {text("height_mm", t("outputsPanel.print.height"))}
        {text("parts", t("outputsPanel.print.parts"))}
        {text("brim_mm", t("outputsPanel.print.brim"))}
        <div className="grid gap-1.5 sm:col-span-2">
          <Label htmlFor="print-assembly">
            {t("outputsPanel.print.assembly")}
          </Label>
          <Input
            id="print-assembly"
            value={print.assembly}
            placeholder="asset-id/v0001, …"
            onChange={(e) => setPrint({ ...print, assembly: e.target.value })}
          />
        </div>
        {toggle("slice", t("outputsPanel.print.slice"))}
        {toggle("supports", t("outputsPanel.print.supports"))}
        <div className="grid gap-1.5">
          <Label htmlFor="print-original">
            {t("outputsPanel.print.against")}
          </Label>
          <Input
            id="print-original"
            value={print.against_version}
            placeholder={t("outputsPanel.print.againstPlaceholder")}
            onChange={(e) =>
              setPrint({
                ...print,
                against_version: e.target.value,
              })
            }
          />
        </div>
      </div>
    </details>
  )
}
