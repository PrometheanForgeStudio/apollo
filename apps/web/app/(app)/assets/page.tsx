"use client"

import Link from "next/link"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { AssetLibrary } from "@workspace/studio-web/assets/library"

import { MarketSearch } from "@/components/studio/market/search"
import { ProjectModels } from "@/components/studio/project-models"
import { PublishButton } from "@/components/studio/publish-button"

export default function AssetsPage() {
  const { t } = useTranslation("studio")
  return (
    <AssetLibrary
      text={{
        empty: t("assetsPage.empty"),
        deleteDescription: (names) =>
          t("assetsPage.deleteDescription", { names }),
        publishColumn: t("assetsPage.game"),
      }}
      actions={
        <>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/assets/batch/" />}
          >
            {t("assetsPage.batches")}
          </Button>
          <ProjectModels />
          <MarketSearch />
        </>
      }
      publish={(asset, reload) => (
        <PublishButton
          asset={asset.id}
          version={asset.packaged ?? null}
          published={asset.published}
          onPublished={reload}
        />
      )}
    />
  )
}
