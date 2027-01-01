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
} from "@workspace/studio-web/assets/badges"
import { assetHref } from "@workspace/studio-web/api"
import type { AssetSummary } from "@workspace/studio-web/types/assets"
import { statusOf } from "@workspace/studio-web/assets/filters"
import type { Publish } from "@workspace/studio-web/assets/publish"

export function AssetTable({
  assets,
  chosen,
  toggle,
  setSelected,
  publishTo,
  publish,
  publishColumn,
  reload,
}: {
  assets: AssetSummary[]
  chosen: string[]
  toggle: (id: string, on: boolean) => void
  setSelected: (ids: string[]) => void
  publishTo: string | null | undefined
  publish?: Publish
  publishColumn: string
  reload: () => void
}) {
  const { t } = useTranslation("studioWeb")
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
          {publishTo ? <TableHead>{publishColumn}</TableHead> : null}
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
                {publish && a.packaged ? publish(a, reload) : null}
              </TableCell>
            ) : null}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
