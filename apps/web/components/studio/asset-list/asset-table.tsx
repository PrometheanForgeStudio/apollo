"use client"

import Link from "next/link"
import { useTranslation } from "react-i18next"
import { Checkbox } from "@workspace/ui/components/checkbox"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import {
  LevelBadge,
  LicenceBadge,
  StatusBadge,
} from "@/components/studio/badges"
import { PublishButton } from "@/components/studio/publish-button"
import { assetHref } from "@workspace/studio-web/api"
import type { AssetSummary } from "@/lib/studio/types"
import { statusOf } from "./filters"

export function AssetTable({
  assets,
  chosen,
  toggle,
  setSelected,
  publishTo,
  reload,
}: {
  assets: AssetSummary[]
  chosen: string[]
  toggle: (id: string, on: boolean) => void
  setSelected: (ids: string[]) => void
  publishTo: string | null | undefined
  reload: () => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-8">
            <Checkbox
              checked={assets.every((a) => chosen.includes(a.id))}
              onCheckedChange={(on) =>
                setSelected(on === true ? assets.map((a) => a.id) : [])
              }
              aria-label={t("assetsPage.selectAll")}
            />
          </TableHead>
          <TableHead>{t("assetsPage.name")}</TableHead>
          <TableHead>{t("assetsPage.categoryEngine")}</TableHead>
          <TableHead>{t("assetsPage.level")}</TableHead>
          <TableHead>{t("assetsPage.licence")}</TableHead>
          <TableHead>{t("assetsPage.status")}</TableHead>
          {publishTo ? <TableHead>{t("assetsPage.game")}</TableHead> : null}
        </TableRow>
      </TableHeader>
      <TableBody>
        {assets.map((a) => (
          <TableRow key={a.id}>
            <TableCell>
              <Checkbox
                checked={chosen.includes(a.id)}
                onCheckedChange={(on) => toggle(a.id, on === true)}
                aria-label={t("assetsPage.select", { name: a.name })}
              />
            </TableCell>
            <TableCell>
              <Link
                href={assetHref(a.id)}
                className="font-medium hover:underline"
              >
                {a.name}
              </Link>
            </TableCell>
            <TableCell className="text-muted-foreground">
              {a.category} · {a.engine}
            </TableCell>
            <TableCell>
              <LevelBadge level={a.latest_version?.level ?? "draft"} />
            </TableCell>
            <TableCell>
              <LicenceBadge classification={a.latest_version?.licence} />
            </TableCell>
            <TableCell>
              <StatusBadge status={statusOf(a)} />
            </TableCell>
            {publishTo ? (
              <TableCell>
                {a.packaged ? (
                  <PublishButton
                    asset={a.id}
                    version={a.packaged}
                    published={a.published}
                    onPublished={reload}
                  />
                ) : null}
              </TableCell>
            ) : null}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
