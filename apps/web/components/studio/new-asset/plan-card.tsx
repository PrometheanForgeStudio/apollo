"use client"

import { PencilIcon, PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"
import { Muted, Problem } from "@/components/studio/common"
import { StageTimeline } from "@/components/studio/stage-timeline"
import type { Plan } from "./types"

export function PlanCard({
  plan,
  remote,
  setRemote,
  usesRemote,
  busy,
  usable,
  missing,
  reviseId,
  start,
}: {
  plan: Plan | null | undefined
  remote: boolean
  setRemote: (remote: boolean) => void
  usesRemote: boolean
  busy: boolean
  usable: boolean
  missing: boolean
  reviseId: string | null
  start: (run: boolean) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card className="h-fit">
      <CardHeader>
        <CardTitle>{t("newAssetPage.plan")}</CardTitle>
        <CardDescription>{t("newAssetPage.planHint")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {!plan ? <Muted>{t("newAssetPage.planning")}</Muted> : null}
        <Problem error={plan?.ok === false ? plan.error : undefined} />
        {plan?.plan ? <StageTimeline plan={plan.plan} /> : null}
        <div className="flex items-start gap-2">
          <Switch id="remote" checked={remote} onCheckedChange={setRemote} />
          <Label htmlFor="remote" className="leading-snug">
            {t("newAssetPage.allowRemote")}
          </Label>
        </div>
        {usesRemote ? (
          <p className="text-xs text-amber-600 dark:text-amber-300">
            {t("newAssetPage.usesRemote")}
          </p>
        ) : null}
        <Button
          onClick={() => start(true)}
          disabled={busy || !usable || missing || plan?.ok === false}
        >
          {busy ? (
            <Spinner data-icon="inline-start" />
          ) : (
            <PlayIcon data-icon="inline-start" />
          )}
          {reviseId
            ? t("newAssetPage.runNewVersion")
            : t("newAssetPage.createAndRun")}
        </Button>
        <Button
          variant="outline"
          onClick={() => start(false)}
          disabled={busy || !usable}
        >
          <PencilIcon data-icon="inline-start" />
          {t("newAssetPage.openFirst")}
        </Button>
      </CardContent>
    </Card>
  )
}
