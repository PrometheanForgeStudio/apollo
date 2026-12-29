"use client"

import { useTranslation } from "react-i18next"
import { Badge } from "@workspace/ui/components/badge"
import type { LicenceSummary } from "@/lib/studio/types"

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
