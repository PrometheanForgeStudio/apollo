"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { CardAction } from "@workspace/ui/components/card"
import { Choice } from "@/components/studio/common"
import type { Comparison } from "@workspace/viewer/glb-view"
import type { AssetDetail } from "@/lib/studio/types"

export function CompareControls({
  asset,
  version,
  status,
  against,
  setAgainst,
  mode,
  setMode,
  compare,
  makeCurrent,
}: {
  asset: AssetDetail
  version: string
  status: string
  against: string
  setAgainst: (version: string) => void
  mode: Comparison["mode"]
  setMode: (mode: Comparison["mode"]) => void
  compare: Comparison | undefined
  makeCurrent: () => void
}) {
  const { t } = useTranslation("studio")
  return (
    <CardAction className="flex flex-wrap items-center justify-end gap-2">
      {version !== asset.latest && status === "completed" ? (
        <Button
          size="sm"
          variant="outline"
          onClick={makeCurrent}
          title={t("assetViewPage.makeNewestHint")}
        >
          {t("assetViewPage.makeNewest")}
        </Button>
      ) : null}
      <span className="text-xs text-muted-foreground">
        {t("assetViewPage.compareWith")}
      </span>
      <div className="w-28">
        <Choice
          value={against === version ? "" : against}
          choices={[
            {
              value: "",
              label: t("assetViewPage.nothing"),
            },
            ...asset.versions
              .filter((v) => v !== version)
              .map((v) => ({ value: v, label: v })),
          ]}
          onChange={setAgainst}
        />
      </div>
      {compare ? (
        <div className="w-32">
          <Choice
            value={mode}
            choices={[
              {
                value: "slider",
                label: t("assetViewPage.slider"),
              },
              {
                value: "side",
                label: t("assetViewPage.sideBySide"),
              },
            ]}
            onChange={(v) => setMode(v as Comparison["mode"])}
          />
        </div>
      ) : null}
    </CardAction>
  )
}
