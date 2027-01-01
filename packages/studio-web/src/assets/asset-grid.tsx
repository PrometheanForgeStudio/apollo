"use client"

import Link from "next/link"
import { PackageIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Card, CardContent } from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import {
  LevelBadge,
  LicenceBadge,
  StatusBadge,
} from "@workspace/studio-web/assets/badges"
import { ModelThumbnail, fileKind } from "@workspace/studio-web/files/file-preview"
import { assetHref, versionUrl } from "@workspace/studio-web/api"
import type { AssetSummary } from "@workspace/studio-web/types/assets"
import { statusOf } from "@workspace/studio-web/assets/filters"
import type { Publish } from "@workspace/studio-web/assets/publish"

export function AssetGrid({
  assets,
  chosen,
  toggle,
  publishTo,
  publish,
  reload,
}: {
  assets: AssetSummary[]
  chosen: string[]
  toggle: (id: string, on: boolean) => void
  publishTo: string | null | undefined
  publish?: Publish
  reload: () => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      {assets.map((a) => {
        // The pipeline's picture, else the result itself: not every pipeline renders one.
        const shown =
          a.latest_version?.thumbnail ?? a.latest_version?.main_artifact
        const url =
          shown && a.latest ? versionUrl(a.id, a.latest, shown.path) : null
        const kind = shown ? fileKind(shown.path) : null
        return (
          <Card key={a.id} className="relative pt-0">
            <div className="checker aspect-[4/3] overflow-hidden rounded-t-xl">
              {url && kind === "image" ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={url} alt="" className="size-full object-contain" />
              ) : url && kind === "model" ? (
                // The render's own grey, so the whole model shows with no edges.
                <div className="size-full text-muted-foreground has-[img]:bg-[#2a2a2a]">
                  <ModelThumbnail
                    url={url}
                    bytes={a.latest_version?.main_artifact?.bytes}
                  />
                </div>
              ) : (
                <div className="flex size-full items-center justify-center">
                  <PackageIcon className="size-8 text-muted-foreground" />
                </div>
              )}
            </div>
            <CardContent className="grid gap-2">
              <div className="flex items-center gap-2">
                <Checkbox
                  checked={chosen.includes(a.id)}
                  onCheckedChange={(on) => toggle(a.id, on === true)}
                  aria-label={t("assetsPage.select", { name: a.name })}
                  className="relative z-10"
                />
                <Link
                  href={assetHref(a.id)}
                  className="truncate font-medium after:absolute after:inset-0"
                >
                  {a.name}
                </Link>
              </div>
              <p className="text-xs text-muted-foreground">
                {a.category} · {a.engine}
                {a.open_notes
                  ? ` · ${t("assetsPage.openNotes", { count: a.open_notes })}`
                  : ""}
                {a.derived_from
                  ? ` · ${t("assetsPage.variationOf", { asset: a.derived_from.asset })}`
                  : ""}
              </p>
              <div className="flex flex-wrap gap-1">
                <LevelBadge level={a.latest_version?.level ?? "draft"} />
                <LicenceBadge classification={a.latest_version?.licence} />
                {statusOf(a) !== "completed" && statusOf(a) !== "planned" ? (
                  <StatusBadge status={statusOf(a)} />
                ) : null}
              </div>
              {publishTo && publish && a.packaged ? (
                // Above the card's own link, which covers it.
                <div className="relative z-10">
                  {publish(a, reload)}
                </div>
              ) : null}
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}
