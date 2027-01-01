"use client"

import { useTranslation } from "react-i18next"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { cn } from "@workspace/ui/lib/utils"
import { LicenceBadge } from "@workspace/studio-web/assets/badges"
import { FitBadge } from "@/components/studio/fit-badge"
import type {
  Classification,
  LicenceRecord,
  Provider,
} from "@/lib/studio/types"

const WORST: Classification[] = [
  "non-commercial",
  "territory-restricted",
  "unknown",
  "conditional",
  "commercial-clear",
  "not-applicable",
]
const worst = (licences: LicenceRecord[]) =>
  WORST.find((c) => licences.some((l) => l.classification === c)) ?? "unknown"

export function ProviderCard({
  provider: p,
  onInstall,
}: {
  provider: Provider
  onInstall: () => void
}) {
  const { t } = useTranslation("studio")
  const reasons = p.assessment.reasons.filter(Boolean)
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          {p.name}
          <FitBadge level={p.assessment.level} />
          <LicenceBadge classification={worst(p.licences)} />
          {p.status.version ? (
            <span className="font-mono text-xs font-normal text-muted-foreground">
              {p.status.version}
            </span>
          ) : null}
        </CardTitle>
        <CardDescription className="font-mono text-xs">
          {p.id} · {p.kind}
          {p.remote ? ` · ${t("toolsPage.remote")}` : ""}
        </CardDescription>
        <CardAction className="flex gap-2">
          {p.homepage.startsWith("http") ? (
            <a
              href={p.homepage}
              target="_blank"
              rel="noreferrer"
              className="text-sm underline underline-offset-4"
            >
              {t("toolsPage.homepage")}
            </a>
          ) : null}
          {!p.status.installed && p.installable ? (
            <Button size="sm" variant="outline" onClick={onInstall}>
              {t("toolsPage.install")}
            </Button>
          ) : null}
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm">
        <div className="flex flex-wrap gap-1.5">
          {p.capabilities.map((c) => (
            <Badge
              key={c.id}
              variant="outline"
              title={c.summary}
              className="font-mono"
            >
              {c.id}
            </Badge>
          ))}
        </div>
        {reasons.length ? (
          <ul
            className={cn(
              "list-disc pl-4 text-xs",
              p.assessment.level === "suitable"
                ? "text-muted-foreground"
                : "text-amber-600 dark:text-amber-300"
            )}
          >
            {reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        ) : null}
        <div className="grid gap-1 text-xs text-muted-foreground sm:grid-cols-2">
          <span>
            {t("toolsPage.os", { list: p.requirements.os.join(", ") })}
          </span>
          <span>
            {t("toolsPage.accelerators", {
              list: p.requirements.accelerators.join(", "),
            })}
          </span>
          {p.requirements.min_memory_gb ? (
            <span>
              {t("toolsPage.memory", {
                gb: p.requirements.min_memory_gb,
              })}
              {p.requirements.recommended_memory_gb
                ? ` ${t("toolsPage.memoryRecommended", { gb: p.requirements.recommended_memory_gb })}`
                : ""}
            </span>
          ) : null}
          {p.requirements.disk_gb ? (
            <span>{t("toolsPage.disk", { gb: p.requirements.disk_gb })}</span>
          ) : null}
          <span>
            {p.requirements.network
              ? t("toolsPage.networkNeeded")
              : t("toolsPage.networkOffline")}
            {p.requirements.uploads_user_data
              ? ` · ${t("toolsPage.uploadsData")}`
              : ""}
          </span>
          <span>{t("toolsPage.cost", { cost: p.requirements.cost })}</span>
        </div>
        {!p.status.installed && !p.installable && p.install_hint ? (
          <p className="text-xs">
            {t("toolsPage.toInstall", { hint: p.install_hint })}
          </p>
        ) : null}
        {p.requirements.evidence ? (
          <p className="text-xs text-muted-foreground">
            {t("toolsPage.evidence", {
              evidence: p.requirements.evidence,
            })}
          </p>
        ) : null}
        {p.status.location ? (
          <p className="truncate font-mono text-xs text-muted-foreground">
            {p.status.location}
          </p>
        ) : null}
        {p.licences.length ? (
          <details className="text-xs">
            <summary className="cursor-pointer text-muted-foreground">
              {t("toolsPage.licences", { number: p.licences.length })}
            </summary>
            <ul className="mt-1 grid gap-1">
              {p.licences.map((l) => (
                <li key={l.component}>
                  <span className="font-medium">{l.component}</span>:{" "}
                  {l.classification}
                  {l.code_licence
                    ? ` · ${t("toolsPage.codeLicence", { licence: l.code_licence })}`
                    : ""}
                  {l.weights_licence
                    ? ` · ${t("toolsPage.weightsLicence", { licence: l.weights_licence })}`
                    : ""}
                  {l.conditions?.length ? ` · ${l.conditions.join("; ")}` : ""}
                  {` · ${l.verified_on ? t("toolsPage.verified", { date: l.verified_on }) : t("toolsPage.notVerified")}`}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </CardContent>
    </Card>
  )
}
