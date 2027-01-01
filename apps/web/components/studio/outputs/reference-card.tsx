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
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { apiUrl } from "@workspace/studio-web/api"
import { Muted } from "@workspace/studio-web/ui"
import type { Outputs } from "./use-outputs"

export function ReferenceCard({
  asset,
  outputs,
}: {
  asset: string
  outputs: Outputs
}) {
  const { t } = useTranslation("studio")
  const {
    busy,
    from,
    setFrom,
    reference,
    missing,
    setMissing,
    project,
    upload,
  } = outputs
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("outputsPanel.reference.title")}</CardTitle>
        <CardDescription>
          {t("outputsPanel.reference.description")}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {missing ? (
          <Muted>{t("outputsPanel.reference.none")}</Muted>
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={reference}
            src={apiUrl(`/assets/${asset}/reference?t=${reference}`)}
            alt={t("outputsPanel.reference.alt")}
            onError={() => setMissing(true)}
            className="checker max-h-64 justify-self-start rounded-md"
          />
        )}
        <Input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          aria-label={t("outputsPanel.reference.title")}
          disabled={!!busy}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void upload(file)
          }}
        />
        <div className="flex flex-wrap items-end gap-3">
          {(["azimuth", "elevation"] as const).map((key) => (
            <div key={key} className="grid gap-1.5">
              <Label htmlFor={`view-${key}`}>
                {key === "azimuth"
                  ? t("outputsPanel.reference.azimuth")
                  : t("outputsPanel.reference.elevation")}
              </Label>
              <Input
                id={`view-${key}`}
                type="number"
                className="w-28"
                value={from[key]}
                onChange={(e) => setFrom({ ...from, [key]: e.target.value })}
              />
            </div>
          ))}
          <Button
            size="sm"
            variant="outline"
            disabled={!!busy || missing}
            onClick={project}
          >
            {busy === "projection" ? (
              <Spinner data-icon="inline-start" />
            ) : null}
            {t("outputsPanel.reference.project")}
          </Button>
        </div>
        <Muted>{t("outputsPanel.reference.projectHint")}</Muted>
      </CardContent>
    </Card>
  )
}
