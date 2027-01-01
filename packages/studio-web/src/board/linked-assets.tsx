"use client"

import Link from "next/link"
import { useTranslation } from "react-i18next"
import { XIcon } from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Muted } from "@workspace/studio-web/ui"
import { assetHref, useStudio } from "@workspace/studio-web/api"
import type { Task } from "@workspace/studio-web/types/tasks"
import type { Change } from "@workspace/studio-web/board/types"

export function LinkedAssets({ task, change }: { task: Task; change: Change }) {
  const { t } = useTranslation("studioWeb")
  const { data } = useStudio<{
    assets: { id: string; name: string; category: string }[]
  }>("/assets")
  const linked = task.assets ?? []
  const library = data?.assets ?? []
  return (
    <div className="grid gap-2">
      {linked.map((id) => {
        const asset = library.find((a) => a.id === id)
        const name = asset?.name ?? t("board.missingAsset", { id })
        return (
          <div key={id} className="flex items-center gap-2">
            {asset ? (
              <Link
                className="min-w-0 flex-1 break-words underline"
                href={assetHref(id)}
              >
                {name}
              </Link>
            ) : (
              <span className="min-w-0 flex-1 break-words">{name}</span>
            )}
            {asset ? <Badge variant="outline">{asset.category}</Badge> : null}
            <Button
              type="button"
              size="icon-xs"
              variant="ghost"
              aria-label={t("board.unlink", { name })}
              onClick={() =>
                void change({ assets: linked.filter((a) => a !== id) })
              }
            >
              <XIcon />
            </Button>
          </div>
        )
      })}
      {linked.length ? null : <Muted>{t("board.noAssets")}</Muted>}
      <NativeSelect
        aria-label={t("board.linkAsset")}
        value=""
        onChange={(e) => void change({ assets: [...linked, e.target.value] })}
      >
        <NativeSelectOption value="">{t("board.linkAsset")}</NativeSelectOption>
        {library
          .filter((a) => !linked.includes(a.id))
          .map((a) => (
            <NativeSelectOption key={a.id} value={a.id}>
              {a.name}
            </NativeSelectOption>
          ))}
      </NativeSelect>
    </div>
  )
}
