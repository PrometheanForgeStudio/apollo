"use client"

import Link from "next/link"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Label } from "@workspace/ui/components/label"
import { Choice, Muted } from "@workspace/studio-web/ui"
import { assetHref } from "@workspace/studio-web/api"
import type { AssetSummary } from "@/lib/studio/types"

/** Whose run of a standard workflow is drawn on the canvas. */
export function ShownAsset({
  shown,
  assets,
  last,
  pick,
}: {
  shown: string
  assets: { assets: AssetSummary[] } | undefined
  last: { loaded: boolean; version: string }
  pick: (id: string) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Label htmlFor="shown-asset">{t("workflows.showRun")}</Label>
      <div className="w-56">
        <Choice
          id="shown-asset"
          value={shown}
          choices={[
            { value: "", label: "—" },
            ...(assets?.assets ?? []).map((a) => ({
              value: a.id,
              label: a.name,
            })),
          ]}
          onChange={pick}
        />
      </div>
      {shown ? (
        <Button
          size="sm"
          variant="ghost"
          nativeButton={false}
          render={<Link href={assetHref(shown, { v: last.version })} />}
        >
          {t("workflows.openAsset")}
        </Button>
      ) : null}
      {shown && last.loaded && !last.version ? (
        <Muted>{t("workflows.noRun")}</Muted>
      ) : null}
    </div>
  )
}
