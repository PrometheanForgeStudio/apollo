"use client"

import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Confirm, done } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import type { AssetDetail } from "@/lib/studio/types"

export function DeleteConfirm({
  id,
  asset,
  open,
  onClose,
}: {
  id: string
  asset: AssetDetail
  open: boolean
  onClose: () => void
}) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  return (
    <Confirm
      open={open}
      title={t("assetViewPage.deleteTitle", { name: asset.name })}
      description={t("assetViewPage.deleteDescription", { id: asset.id })}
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
