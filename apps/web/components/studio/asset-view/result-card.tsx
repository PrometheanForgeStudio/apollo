"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { formatBytes } from "@workspace/app-shell/lib/format"
import { Muted } from "@workspace/studio-web/ui"
import type { Comparison } from "@workspace/viewer/glb-view"
import type { Draft } from "@workspace/studio-web/types/reviews"
import { soundsOf } from "@/components/studio/sound-result"
import { spritesOf } from "@/components/studio/sprite-result"
import { LiveModel } from "@/components/studio/live-model"
import { PhonePreview } from "@/components/studio/phone-preview"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"
import { CompareControls } from "./compare-controls"
import { EditingTools } from "./editing-tools"
import { ModelView } from "./model-view"
import { OtherResult } from "./other-result"
import type { ModelViewer } from "./use-model-viewer"
import type { mainGlb } from "./utils"

export function ResultCard({
  id,
  version,
  asset,
  rec,
  otherRec,
  glb,
  otherGlb,
  status,
  against,
  setAgainst,
  mode,
  setMode,
  compare,
  raw,
  viewer,
  draft,
  setDraft,
  setRun,
  makeCurrent,
  onOpenFile,
}: {
  id: string
  version: string
  asset: AssetDetail
  rec: VersionRecord
  otherRec: VersionRecord | undefined
  glb: ReturnType<typeof mainGlb>
  otherGlb: ReturnType<typeof mainGlb>
  status: string
  against: string
  setAgainst: React.Dispatch<React.SetStateAction<string>>
  mode: Comparison["mode"]
  setMode: (mode: Comparison["mode"]) => void
  compare: Comparison | undefined
  raw: VersionRecord["artifacts"][string] | undefined
  viewer: ModelViewer
  draft: Draft | null
  setDraft: React.Dispatch<React.SetStateAction<Draft | null>>
  setRun: (run: string) => void
  makeCurrent: () => void
  onOpenFile: (path: string) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {glb || spritesOf(rec).length || soundsOf(rec).length
            ? t("assetViewPage.result")
            : t("assetViewPage.noResult")}
        </CardTitle>
        {glb ? (
          <CardDescription className="font-mono text-xs">
            {glb.path} · {formatBytes(glb.bytes)}
          </CardDescription>
        ) : null}
        {glb && asset.versions.length > 1 ? (
          <CompareControls
            asset={asset}
            version={version}
            status={status}
            against={against}
            setAgainst={setAgainst}
            mode={mode}
            setMode={setMode}
            compare={compare}
            makeCurrent={makeCurrent}
          />
        ) : null}
      </CardHeader>
      <CardContent className="grid gap-3">
        {against && against !== version && otherRec && !otherGlb ? (
          <Muted>{t("assetViewPage.noModel", { version: against })}</Muted>
        ) : null}
        {rec.stages.change?.status === "running" ? (
          <LiveModel key={version} asset={id} version={version} />
        ) : null}
        {glb ? (
          <ModelView
            id={id}
            version={version}
            path={glb.path}
            asset={asset}
            rec={rec}
            compare={compare}
            viewer={viewer}
            draft={draft}
            setDraft={setDraft}
            setAgainst={setAgainst}
          />
        ) : (
          <OtherResult
            asset={id}
            record={rec}
            version={version}
            fallback={<div className="checker h-[40vh] rounded-lg" />}
          />
        )}
        {status !== "running" ? (
          <EditingTools
            asset={id}
            version={version}
            record={rec}
            onStarted={setRun}
          />
        ) : null}
        {glb ? (
          <PhonePreview key={`phone-${version}`} asset={id} version={version} />
        ) : null}
        {raw && glb && raw.path !== glb.path ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => onOpenFile(raw.path)}
          >
            {t("assetViewPage.showRaw")}
          </Button>
        ) : null}
      </CardContent>
    </Card>
  )
}
