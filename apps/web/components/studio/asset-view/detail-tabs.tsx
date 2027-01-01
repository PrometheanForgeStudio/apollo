"use client"

import { useTranslation } from "react-i18next"
import { Card, CardContent } from "@workspace/ui/components/card"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import { Muted } from "@workspace/studio-web/ui"
import { type Shown } from "@workspace/studio-web/files/file-preview"
import { OutputsPanel } from "@/components/studio/outputs-panel"
import { LicencePanel } from "@/components/studio/licence-panel"
import { HistoryFeed } from "@workspace/studio-web/history/history-feed"
import { useModelFacts } from "@/components/studio/version-facts"
import type { AssetDetail, Note, VersionRecord } from "@/lib/studio/types"
import { CompareTab } from "./compare-tab"
import { ExportTab } from "./export-tab"
import { ProvenanceTab } from "@workspace/studio-web/assets/provenance-tab"
import { ValidationTab } from "./validation-tab"
import type { mainGlb } from "./utils"

/** Everything known about the version, below its result. */
export function DetailTabs({
  id,
  version,
  asset,
  rec,
  glb,
  status,
  notes,
  reloadNotes,
  setRun,
  openVersion,
  onOpenFile,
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
  glb: ReturnType<typeof mainGlb>
  status: string
  notes: Note[] | undefined
  reloadNotes: () => void
  setRun: (run: string) => void
  openVersion: (version: string) => void
  onOpenFile: (path: string) => void
  packaged: VersionRecord["artifacts"][string][]
  file: (path: string) => Shown
  dest: string
  setDest: (dest: string) => void
  disclose: () => void
}) {
  const { t } = useTranslation("studio")
  const facts = useModelFacts()
  return (
    <Tabs defaultValue="validation" className="min-w-0">
      <TabsList className="max-w-full justify-start overflow-x-auto">
        {glb ? (
          <TabsTrigger value="checks">{t("assetViewPage.checks")}</TabsTrigger>
        ) : null}
        <TabsTrigger value="validation">
          {t("assetViewPage.validation")}
          {rec.validation && !rec.validation.passed ? " ✗" : ""}
        </TabsTrigger>
        <TabsTrigger value="licence">{t("assetViewPage.licence")}</TabsTrigger>
        <TabsTrigger value="history">{t("assetViewPage.history")}</TabsTrigger>
        <TabsTrigger value="provenance">
          {t("assetViewPage.provenance")}
        </TabsTrigger>
        <TabsTrigger value="export">{t("assetViewPage.export")}</TabsTrigger>
        {glb ? null : (
          <TabsTrigger value="compare">
            {t("assetViewPage.compare")}
          </TabsTrigger>
        )}
      </TabsList>

      {glb ? (
        <TabsContent value="checks" className="pt-2">
          <OutputsPanel
            key={`${id}/${version}`}
            asset={id}
            version={version}
            onStarted={setRun}
          />
        </TabsContent>
      ) : null}

      <ValidationTab
        id={id}
        version={version}
        rec={rec}
        glb={glb}
        status={status}
        reloadNotes={reloadNotes}
        setRun={setRun}
      />

      <TabsContent value="licence" className="pt-2">
        <Card>
          <CardContent>
            {rec.licence ? (
              <LicencePanel licence={rec.licence} />
            ) : (
              <Muted>{t("assetViewPage.noLicence")}</Muted>
            )}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="history" className="pt-2">
        <HistoryFeed
          facts={facts}
          asset={id}
          versions={asset.versions_detail}
          notes={notes ?? []}
          onOpen={openVersion}
        />
      </TabsContent>

      <ProvenanceTab rec={rec} onOpenFile={onOpenFile} />

      <ExportTab
        id={id}
        version={version}
        asset={asset}
        rec={rec}
        packaged={packaged}
        file={file}
        dest={dest}
        setDest={setDest}
        disclose={disclose}
      />

      <CompareTab id={id} asset={asset} version={version} />
    </Tabs>
  )
}
