"use client"

import Link from "next/link"
import { GitBranchIcon, RotateCcwIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { PageTitle } from "@/components/studio/common"
import { PublishButton } from "@/components/studio/publish-button"
import type { AssetDetail, VersionRecord } from "@/lib/studio/types"

export function AssetHeader({
  id,
  asset,
  version,
  rec,
  resumable,
  resume,
  onDelete,
  reload,
}: {
  id: string
  asset: AssetDetail
  version: string
  rec: VersionRecord | undefined
  resumable: boolean
  resume: () => void
  onDelete: () => void
  reload: () => void
}) {
  const { t } = useTranslation("studio")
  return (
    <PageTitle
      title={asset.name}
      description={`${asset.category} · ${asset.engine} · ${asset.id}${asset.brief ? ` · ${asset.brief}` : ""}`}
    >
      {asset.publish_to ? (
        <PublishButton
          asset={id}
          version={rec?.exported ? version : null}
          published={asset.published}
          onPublished={reload}
        />
      ) : null}
      {resumable ? (
        <Button variant="outline" onClick={resume}>
          <RotateCcwIcon data-icon="inline-start" />{" "}
          {t("assetViewPage.resume", { version })}
        </Button>
      ) : null}
      <Button
        nativeButton={false}
        render={
          <Link
            href={`/assets/new/?asset=${id}${version ? `&from=${version}` : ""}`}
          />
        }
      >
        <GitBranchIcon data-icon="inline-start" />{" "}
        {t("assetViewPage.newVersion")}
      </Button>
      <Button variant="destructive" onClick={onDelete}>
        <Trash2Icon data-icon="inline-start" /> {t("assetViewPage.delete")}
      </Button>
    </PageTitle>
  )
}
