"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { TabsContent } from "@workspace/ui/components/tabs"
import type { VersionRecord } from "@/lib/studio/types"
import { Report } from "./report"
import type { mainGlb } from "./utils"

export function ValidationTab({
  id,
  version,
  rec,
  glb,
  status,
  reloadNotes,
  setRun,
}: {
  id: string
  version: string
  rec: VersionRecord
  glb: ReturnType<typeof mainGlb>
  status: string
  reloadNotes: () => void
  setRun: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <TabsContent value="validation" className="grid gap-4 pt-2">
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.assetChecks")}</CardTitle>
          <CardDescription>
            {t("assetViewPage.assetChecksHint")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Report
            asset={id}
            version={version}
            path={rec.validation?.report}
            absent={t("assetViewPage.notValidated")}
            fix={glb && status === "completed" ? rec : undefined}
            onNoted={reloadNotes}
            onStarted={setRun}
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.engineCheck")}</CardTitle>
          <CardDescription>
            {t("assetViewPage.engineCheckHint")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Report
            asset={id}
            version={version}
            path={rec.engine_validation?.report}
            absent={
              rec.stages["engine-import"]?.reason ??
              rec.stages["engine-import"]?.error ??
              t("assetViewPage.notRun")
            }
            fix={glb && status === "completed" ? rec : undefined}
            onNoted={reloadNotes}
            onStarted={setRun}
          />
        </CardContent>
      </Card>
    </TabsContent>
  )
}
