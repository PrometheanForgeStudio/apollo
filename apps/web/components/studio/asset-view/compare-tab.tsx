"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { TabsContent } from "@workspace/ui/components/tabs"
import { formatBytes } from "@workspace/app-shell/lib/format"
import { Choice, Muted } from "@workspace/studio-web/ui"
import { GlbView } from "@workspace/studio-web/files/file-preview"
import { useStudio, versionUrl } from "@workspace/studio-web/api"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"
import { mainGlb } from "./utils"
import { OtherResult } from "./other-result"

function CompareSide({
  asset,
  versions,
  initial,
}: {
  asset: string
  versions: string[]
  initial: string
}) {
  const { t } = useTranslation("studio")
  const [version, setVersion] = React.useState(initial)
  const { data } = useStudio<VersionRecord>(
    `/assets/${asset}/versions/${version}`
  )
  const glb = mainGlb(data)
  return (
    <div className="grid content-start gap-2">
      <Choice
        value={version}
        choices={versions.map((v) => ({ value: v, label: v }))}
        onChange={setVersion}
      />
      {glb ? (
        <GlbView
          src={versionUrl(asset, version, glb.path)}
          className="aspect-square"
        />
      ) : (
        <OtherResult
          asset={asset}
          record={data}
          fallback={
            <Muted>
              {data ? t("assetViewPage.noContent") : t("assetViewPage.loading")}
            </Muted>
          }
        />
      )}
      {data && glb ? (
        <Muted>
          {data.pipeline} · {formatBytes(glb.bytes)}
          {data.validation
            ? ` · ${data.validation.passed ? t("assetViewPage.checksPassed") : t("assetViewPage.checksFailed")}`
            : ""}
        </Muted>
      ) : null}
    </div>
  )
}

export function CompareTab({
  id,
  asset,
  version,
}: {
  id: string
  asset: AssetDetail
  version: string
}) {
  const { t } = useTranslation("studio")
  return (
    <TabsContent value="compare" className="pt-2">
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.compareVersions")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2">
          <CompareSide
            asset={id}
            versions={asset.versions}
            initial={asset.versions.at(-2) ?? version}
          />
          <CompareSide
            asset={id}
            versions={asset.versions}
            initial={asset.latest ?? version}
          />
        </CardContent>
      </Card>
    </TabsContent>
  )
}
