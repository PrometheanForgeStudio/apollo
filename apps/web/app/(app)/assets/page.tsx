"use client"

import * as React from "react"
import Link from "next/link"
import { PackageIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import {
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
} from "@workspace/studio-web/ui"
import { MarketSearch } from "@/components/studio/market/search"
import { ProjectModels } from "@/components/studio/project-models"
import { studio, useStudio } from "@workspace/studio-web/api"
import type { AssetSummary } from "@/lib/studio/types"
import { AssetGrid } from "@/components/studio/asset-list/asset-grid"
import { AssetTable } from "@/components/studio/asset-list/asset-table"
import {
  FILTERS,
  SORTS,
  type Filter,
} from "@/components/studio/asset-list/filters"
import { AssetToolbar } from "@/components/studio/asset-list/toolbar"

export default function AssetsPage() {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<{
    library: string
    publish_to: string | null
    assets: AssetSummary[]
  }>("/assets", 6000)
  const [query, setQuery] = React.useState("")
  const [filter, setFilter] = React.useState<Filter>("all")
  const [view, setView] = React.useState("grid")
  const [selected, setSelected] = React.useState<string[]>([])
  const [deleting, setDeleting] = React.useState<string[] | null>(null)

  const all = data?.assets ?? []
  const test = FILTERS.find(([id]) => id === filter)?.[1] ?? (() => true)
  const searched = all.filter((a) =>
    `${a.name} ${a.category} ${a.brief} ${a.tags.join(" ")}`
      .toLowerCase()
      .includes(query.toLowerCase())
  )
  const [sort, setSort] = React.useState("updated")
  const assets = searched.filter(test).sort(SORTS[sort])
  const chosen = selected.filter((id) => all.some((a) => a.id === id))
  const toggle = (id: string, on: boolean) =>
    setSelected((s) => (on ? [...s, id] : s.filter((x) => x !== id)))

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("assetsPage.title")}
        description={
          data?.publish_to ? (
            <>
              {t("assetsPage.publishedTo", {
                count: all.length,
                folder: data.publish_to,
              })}{" "}
              ·{" "}
              <Link
                href="/settings/project/"
                className="underline underline-offset-4"
              >
                {t("assetsPage.change")}
              </Link>
            </>
          ) : data ? (
            t("assetsPage.library", {
              count: all.length,
              library: data.library,
            })
          ) : (
            t("assetsPage.description")
          )
        }
      >
        {chosen.length > 0 ? (
          <Button variant="destructive" onClick={() => setDeleting(chosen)}>
            <Trash2Icon data-icon="inline-start" />{" "}
            {t("assetsPage.deleteSelected", { number: chosen.length })}
          </Button>
        ) : null}
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/assets/batch/" />}
        >
          {t("assetsPage.batches")}
        </Button>
        <ProjectModels />
        <MarketSearch />
        <Button nativeButton={false} render={<Link href="/assets/new/" />}>
          <PlusIcon data-icon="inline-start" /> {t("assetsPage.newAsset")}
        </Button>
      </PageTitle>

      <AssetToolbar
        searched={searched}
        query={query}
        setQuery={setQuery}
        filter={filter}
        setFilter={setFilter}
        sort={sort}
        setSort={setSort}
        view={view}
        setView={setView}
      />

      <Problem error={error} />
      {!data && !error ? <Muted>{t("assetsPage.loading")}</Muted> : null}
      {data && assets.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
            <PackageIcon className="size-8 text-muted-foreground" />
            <Muted>
              {all.length === 0
                ? t("assetsPage.empty")
                : t("assetsPage.noMatch")}
            </Muted>
          </CardContent>
        </Card>
      ) : null}

      {view === "grid" && assets.length > 0 ? (
        <AssetGrid
          assets={assets}
          chosen={chosen}
          toggle={toggle}
          publishTo={data?.publish_to}
          reload={reload}
        />
      ) : null}

      {view === "list" && assets.length > 0 ? (
        <AssetTable
          assets={assets}
          chosen={chosen}
          toggle={toggle}
          setSelected={setSelected}
          publishTo={data?.publish_to}
          reload={reload}
        />
      ) : null}

      <Confirm
        open={!!deleting}
        title={
          deleting?.length === 1
            ? t("assetsPage.deleteOneTitle")
            : t("assetsPage.deleteManyTitle", { count: deleting?.length ?? 0 })
        }
        description={t("assetsPage.deleteDescription", {
          names: deleting?.join(", "),
        })}
        action={t("assetsPage.delete")}
        destructive
        onClose={() => setDeleting(null)}
        onConfirm={async () => {
          try {
            for (const id of deleting ?? [])
              await studio(`/assets/${id}`, { method: "DELETE" })
            done(t("assetsPage.deleted"))
          } finally {
            setSelected([])
            reload()
          }
        }}
      />
    </div>
  )
}
