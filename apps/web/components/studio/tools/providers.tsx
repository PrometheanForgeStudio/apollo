"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { RefreshCwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Confirm, Muted, Problem } from "@workspace/studio-web/ui"
import { HardwareSummary } from "@/components/studio/hardware-summary"
import { runHref, studio, useStudio } from "@workspace/studio-web/api"
import type {
  AssessmentLevel,
  Hardware,
  Provider,
  Run,
} from "@/lib/studio/types"
import { CapabilitiesCard } from "./capabilities-card"
import { ProviderCard } from "./provider-card"

const ORDER: AssessmentLevel[] = [
  "suitable",
  "reduced",
  "not-installed",
  "external",
  "other-machine",
  "unsupported",
]

export function Providers() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const [refresh, setRefresh] = React.useState(0)
  const { data, error } = useStudio<{
    hardware: Hardware
    providers: Provider[]
  }>(`/providers${refresh ? `?refresh=true&n=${refresh}` : ""}`)
  const [installing, setInstalling] = React.useState<Provider | null>(null)
  const providers = [...(data?.providers ?? [])].sort(
    (a, b) =>
      ORDER.indexOf(a.assessment.level) - ORDER.indexOf(b.assessment.level)
  )

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="grid content-start gap-3">
        <Problem error={error} />
        {!data && !error ? (
          <Muted>{t("toolsPage.checkingEngines")}</Muted>
        ) : null}
        {providers.map((p) => (
          <ProviderCard
            key={p.id}
            provider={p}
            onInstall={() => setInstalling(p)}
          />
        ))}
      </div>
      <div className="grid content-start gap-4">
        <Button variant="outline" onClick={() => setRefresh((n) => n + 1)}>
          <RefreshCwIcon data-icon="inline-start" /> {t("toolsPage.checkAgain")}
        </Button>
        <Card>
          <CardHeader>
            <CardTitle>{t("toolsPage.thisMachine")}</CardTitle>
          </CardHeader>
          <CardContent>
            {data ? (
              <HardwareSummary hw={data.hardware} />
            ) : (
              <Muted>{t("toolsPage.checking")}</Muted>
            )}
          </CardContent>
        </Card>
        <CapabilitiesCard providers={providers} />
      </div>
      <Confirm
        open={!!installing}
        title={t("toolsPage.installTitle", { name: installing?.name })}
        description={t("toolsPage.installDescription")}
        action={t("toolsPage.install")}
        onClose={() => setInstalling(null)}
        onConfirm={async () => {
          const run = await studio<Run>(
            `/providers/${installing?.id}/install`,
            { method: "POST" }
          )
          router.push(runHref(run.id))
        }}
      />
    </div>
  )
}
