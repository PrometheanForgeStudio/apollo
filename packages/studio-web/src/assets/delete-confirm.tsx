"use client"

import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Confirm, done } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import type { AssetDetail } from "@workspace/studio-web/types/assets"

export function DeleteConfirm({
  id,
  asset,
  open,
  description,
  onClose,
}: {
  id: string
  asset: AssetDetail
  open: boolean
  /** What else deleting it means, in the app's words. */
  description: string
  onClose: () => void
}) {
  const { t } = useTranslation("studioWeb")
  const router = useRouter()
  return (
    <Confirm
      open={open}
      title={t("assetViewPage.deleteTitle", { name: asset.name })}
      description={description}
      action={t("assetViewPage.delete")}
      destructive
      onClose={onClose}
      onConfirm={async () => {
        await studio(`/assets/${id}`, { method: "DELETE" })
        done(t("assetViewPage.deleted"))
        router.push("/assets/")
      }}
    />
  )
}
