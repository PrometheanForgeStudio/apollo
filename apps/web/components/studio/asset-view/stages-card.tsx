"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Muted } from "@/components/studio/common"
import { StageTimeline } from "@/components/studio/stage-timeline"
import type { PlanRow, VersionRecord } from "@/lib/studio/types"

export function StagesCard({
  rec,
  running,
  setRunFrom,
  onOpenFile,
}: {
  rec: VersionRecord
  running: boolean | undefined
  setRunFrom: (row: PlanRow) => void
  onOpenFile: (path: string) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("assetViewPage.stages")}</CardTitle>
      </CardHeader>
      <CardContent>
        <StageTimeline
          plan={rec.plan}
          stages={rec.stages}
          approvals={rec.approvals}
          onRunFrom={running ? undefined : setRunFrom}
          onOpenLog={(s) =>
            rec.stages[s]?.log && onOpenFile(rec.stages[s].log!)
          }
        />
        {rec.plan.length === 0 ? (
          <Muted>{t("assetViewPage.waitingRun")}</Muted>
        ) : null}
      </CardContent>
    </Card>
  )
}
