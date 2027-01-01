"use client"

import { useTranslation } from "react-i18next"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"

/** The pictures a gated stage is about to be made from. */
export function GatePictures({
  record,
  stage,
}: {
  record: VersionRecord
  stage: string
}) {
  const { t } = useTranslation("studio")
  const inputs = record.plan.find((row) => row.id === stage)?.inputs ?? {}
  return (
    <div className="grid grid-cols-2 gap-2">
      {Object.entries(inputs).map(([name, ref]) => {
        const art = record.artifacts[ref]
        return art?.kind.startsWith("image.") ? (
          <figure key={name} className="grid gap-1 text-center">
            {/* eslint-disable-next-line @next/next/no-img-element -- the picture being decided on, as it is */}
            <img
              src={versionUrl(record.asset_id, record.version, art.path)}
              alt={t("assetViewPage.picture", {
                name: name === "image" ? t("assetViewPage.front") : name,
              })}
              className="checker max-h-64 justify-self-center rounded-md"
            />
            <figcaption className="text-xs text-muted-foreground">
              {name === "image" ? t("assetViewPage.front") : name}
            </figcaption>
          </figure>
        ) : null
      })}
    </div>
  )
}
