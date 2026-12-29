"use client"

import { useTranslation } from "react-i18next"
import { DownloadIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Spinner } from "@workspace/ui/components/spinner"
import { ConvertedFiles } from "./converted-files"
import { FormatOptions } from "./format-options"
import { FORMATS } from "./types"
import type { Outputs } from "./use-outputs"

export function DownloadCard({ outputs }: { outputs: Outputs }) {
  const { t } = useTranslation("studio")
  const { busy, chosen, setChosen, convert } = outputs
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("outputsPanel.download.title")}</CardTitle>
        <CardDescription>
          {t("outputsPanel.download.description")}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <div className="grid gap-2 sm:grid-cols-2">
          {FORMATS.map((format) => (
            <label key={format} className="flex items-center gap-2 text-sm">
              <Checkbox
                checked={chosen.includes(format)}
                onCheckedChange={(on) =>
                  setChosen((all) =>
                    on === true
                      ? [...all, format]
                      : all.filter((f) => f !== format)
                  )
                }
              />
              <span>
                {t(`outputsPanel.formats.${format}.label`)}{" "}
                <span className="text-muted-foreground">
                  {t(`outputsPanel.formats.${format}.use`)}
                </span>
              </span>
            </label>
          ))}
        </div>
        <FormatOptions outputs={outputs} />
        <Button
          size="sm"
          className="justify-self-start"
          disabled={!!busy || !chosen.length}
          onClick={() =>
            chosen.length === 1
              ? convert(chosen[0]!)
              : convert("bundle", chosen)
          }
        >
          {busy && (busy === "bundle" || busy === chosen[0]) ? (
            <Spinner data-icon="inline-start" />
          ) : (
            <DownloadIcon data-icon="inline-start" />
          )}
          {chosen.length > 1
            ? t("outputsPanel.download.makeZip")
            : t("outputsPanel.download.makeFile")}
        </Button>
        <ConvertedFiles outputs={outputs} />
      </CardContent>
    </Card>
  )
}
