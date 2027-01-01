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
import { TabsContent } from "@workspace/ui/components/tabs"
import { Muted } from "@workspace/studio-web/ui"
import { FileGrid, type Shown } from "@workspace/studio-web/files/file-preview"
import { RobloxExport } from "@/components/studio/roblox-export"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"

export function ExportTab({
  id,
  version,
  asset,
  rec,
  packaged,
  file,
  dest,
  setDest,
  disclose,
}: {
  id: string
  version: string
  asset: AssetDetail
  rec: VersionRecord
  packaged: VersionRecord["artifacts"][string][]
  file: (path: string) => Shown
  dest: string
  setDest: (dest: string) => void
  disclose: () => void
}) {
  const { t } = useTranslation("studio")
  return (
    <TabsContent value="export" className="pt-2">
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.package")}</CardTitle>
          <CardDescription>
            {rec.exported
              ? t("assetViewPage.packaged", {
                  engine: asset.engine,
                })
              : t("assetViewPage.notPackaged")}
          </CardDescription>
        </CardHeader>
        {rec.exported ? (
          <CardContent className="grid gap-4">
            <FileGrid
              files={packaged.map((a) => ({
                ...file(a.path),
                bytes: a.bytes,
              }))}
            />
            <div className="grid gap-1.5">
              <Muted>{t("assetViewPage.destinationHint")}</Muted>
              <div className="flex flex-wrap gap-2">
                <Input
                  value={dest}
                  onChange={(e) => setDest(e.target.value)}
                  placeholder="/path/to/game/assets/props"
                  aria-label={t("assetViewPage.destination")}
                  className="min-w-64 flex-1 font-mono text-xs"
                />
                <Button variant="outline" onClick={disclose} disabled={!dest}>
                  {t("assetViewPage.writeDisclosure")}
                </Button>
              </div>
            </div>
            <RobloxExport
              key={version}
              asset={id}
              version={version}
              to={dest}
            />
          </CardContent>
        ) : null}
      </Card>
    </TabsContent>
  )
}
