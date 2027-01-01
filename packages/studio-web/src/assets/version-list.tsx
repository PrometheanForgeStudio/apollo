"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { cn } from "@workspace/ui/lib/utils"
import { LevelBadge, StatusBadge } from "@workspace/studio-web/assets/badges"
import { Muted } from "@workspace/studio-web/ui"
import type { AssetDetail } from "@workspace/studio-web/types/assets"

export function VersionList({
  asset,
  version,
  onOpen,
}: {
  asset: AssetDetail
  version: string
  onOpen: (version: string) => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <Card className="h-fit">
      <CardHeader>
        <CardTitle className="text-sm">{t("assetViewPage.versions")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-1">
        {[...asset.versions_detail].reverse().map((v) => (
          <button
            key={v.version}
            type="button"
            aria-current={v.version === version}
            onClick={() => onOpen(v.version)}
            className={cn(
              "grid gap-1 rounded-md px-2 py-1.5 text-left hover:bg-muted",
              v.version === version && "bg-muted"
            )}
          >
            <span className="text-sm font-medium">
              {v.version}
              {v.parent ? (
                <span className="text-xs text-muted-foreground">
                  {" "}
                  {t("assetViewPage.from", { version: v.parent })}
                </span>
              ) : null}
            </span>
            <span className="flex flex-wrap gap-1">
              <LevelBadge level={v.level} />
              {v.interrupted || v.status !== "completed" ? (
                <StatusBadge
                  status={v.interrupted ? "interrupted" : v.status}
                />
              ) : null}
            </span>
          </button>
        ))}
        {asset.versions_detail.length === 0 ? (
          <Muted>{t("assetViewPage.noVersions")}</Muted>
        ) : null}
      </CardContent>
    </Card>
  )
}
