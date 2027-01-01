"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { GlbView } from "@workspace/studio-web/files/file-preview"
import type { Comparison } from "@workspace/viewer/glb-view"
import type { Draft } from "@workspace/studio-web/types/reviews"
import { versionUrl } from "@workspace/studio-web/api"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"
import type { ModelViewer } from "./use-model-viewer"

export function ModelView({
  id,
  version,
  path,
  asset,
  rec,
  compare,
  viewer,
  draft,
  setDraft,
  setAgainst,
}: {
  id: string
  version: string
  path: string
  asset: AssetDetail
  rec: VersionRecord
  compare: Comparison | undefined
  viewer: ModelViewer
  draft: Draft | null
  setDraft: React.Dispatch<React.SetStateAction<Draft | null>>
  setAgainst: React.Dispatch<React.SetStateAction<string>>
}) {
  const { t } = useTranslation("studio")
  const { marks, pins, pin, select, openNote, setPinsShown, setController } =
    viewer
  return (
    <GlbView
      src={versionUrl(id, version, path)}
      className="h-[calc(100vh-24rem)] min-h-80"
      tools
      compare={compare}
      marks={marks}
      pins={pins}
      onPin={openNote}
      onSelect={select}
      onController={setController}
      onPick={draft ? pin : undefined}
      actions={[
        {
          key: "n",
          label: t("assetViewPage.addNote"),
          run: () => setDraft((d) => d ?? { text: "", point: null }),
        },
        ...(rec.parent && asset.versions.includes(rec.parent)
          ? [
              {
                key: "c",
                label: t("assetViewPage.compareWithVersion", {
                  version: rec.parent,
                }),
                run: () => setAgainst((v) => (v ? "" : rec.parent!)),
              },
            ]
          : []),
        ...(["open", "all", "none"] as const).map((v) => ({
          label: t(`assetViewPage.notePins.${v}`),
          run: () => setPinsShown(v),
        })),
      ]}
    />
  )
}
