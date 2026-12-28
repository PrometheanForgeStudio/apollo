"use client"

import * as React from "react"
import Link from "next/link"
import { PackageIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import {
  ToggleGroup,
  ToggleGroupItem,
} from "@workspace/ui/components/toggle-group"

import {
  LevelBadge,
  LicenceBadge,
  StatusBadge,
} from "@/components/studio/badges"
import {
  Choice,
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
} from "@/components/studio/common"
import { ModelThumbnail, fileKind } from "@/components/studio/file-preview"
import { MarketSearch } from "@/components/studio/market"
import { ProjectModels } from "@/components/studio/project-models"
import { PublishButton } from "@/components/studio/publish-button"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import type { AssetSummary } from "@/lib/studio/types"

type Filter =
  | "all"
  | "exported"
  | "needsWork"
  | "running"
  | "rightsUnknown"
  | "openNotes"
  | "waiting"

const FILTERS: [Filter, (a: AssetSummary) => boolean][] = [
  ["all", () => true],
  ["exported", (a) => a.latest_version?.level === "exported"],
  [
    "needsWork",
    (a) =>
      ["failed", "cancelled", "rejected"].includes(
        a.latest_version?.status ?? ""
      ),
  ],
  ["running", (a) => a.latest_version?.status === "running"],
  [
    "rightsUnknown",
    (a) => (a.latest_version?.licence ?? "unknown") === "unknown",
  ],
  ["openNotes", (a) => (a.open_notes ?? 0) > 0],
  ["waiting", (a) => a.latest_version?.status === "awaiting-approval"],
]

const SORTS: Record<string, (a: AssetSummary, b: AssetSummary) => number> = {
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  name: (a, b) => a.name.localeCompare(b.name),
  notes: (a, b) => (b.open_notes ?? 0) - (a.open_notes ?? 0),
  heaviest: (a, b) =>
    (b.latest_version?.main_artifact?.bytes ?? 0) -
    (a.latest_version?.main_artifact?.bytes ?? 0),
}

const statusOf = (a: AssetSummary) =>
  a.latest_version
    ? a.latest_version.interrupted
      ? "interrupted"
      : a.latest_version.status
    : "planned"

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

      <div className="flex flex-wrap items-center gap-2">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t("assetsPage.searchPlaceholder")}
          className="w-72"
          aria-label={t("assetsPage.search")}
        />
        <ToggleGroup
          value={[filter]}
          onValueChange={(v) => v[0] && setFilter(v[0] as Filter)}
          variant="outline"
          size="sm"
          className="max-w-full flex-wrap"
        >
          {FILTERS.map(([id, matches]) => (
            <ToggleGroupItem key={id} value={id}>
              {t(`assetsPage.filter.${id}`)}{" "}
              <span className="text-muted-foreground">
                {searched.filter(matches).length}
              </span>
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <div className="ml-auto w-40">
          <Choice
            value={sort}
            choices={[
              { value: "updated", label: t("assetsPage.sortRecent") },
              { value: "name", label: t("assetsPage.sortName") },
              { value: "notes", label: t("assetsPage.sortNotes") },
              { value: "heaviest", label: t("assetsPage.sortHeaviest") },
            ]}
            onChange={setSort}
          />
        </div>
        <ToggleGroup
          value={[view]}
          onValueChange={(v) => v[0] && setView(String(v[0]))}
          variant="outline"
          size="sm"
        >
          <ToggleGroupItem value="grid">{t("assetsPage.grid")}</ToggleGroupItem>
          <ToggleGroupItem value="list">{t("assetsPage.list")}</ToggleGroupItem>
        </ToggleGroup>
      </div>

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
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {assets.map((a) => {
            // The pipeline's picture, else the result itself: not every pipeline renders one.
            const shown =
              a.latest_version?.thumbnail ?? a.latest_version?.main_artifact
            const url =
              shown && a.latest ? versionUrl(a.id, a.latest, shown.path) : null
            const kind = shown ? fileKind(shown.path) : null
            return (
              <Card key={a.id} className="relative pt-0">
                <div className="checker aspect-[4/3] overflow-hidden rounded-t-xl">
                  {url && kind === "image" ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={url}
                      alt=""
                      className="size-full object-contain"
                    />
                  ) : url && kind === "model" ? (
                    // The render's own grey, so the whole model shows with no edges.
                    <div className="size-full text-muted-foreground has-[img]:bg-[#2a2a2a]">
                      <ModelThumbnail
                        url={url}
                        bytes={a.latest_version?.main_artifact?.bytes}
                      />
                    </div>
                  ) : (
                    <div className="flex size-full items-center justify-center">
                      <PackageIcon className="size-8 text-muted-foreground" />
                    </div>
                  )}
                </div>
                <CardContent className="grid gap-2">
                  <div className="flex items-center gap-2">
                    <Checkbox
                      checked={chosen.includes(a.id)}
                      onCheckedChange={(on) => toggle(a.id, on === true)}
                      aria-label={t("assetsPage.select", { name: a.name })}
                      className="relative z-10"
                    />
                    <Link
                      href={assetHref(a.id)}
                      className="truncate font-medium after:absolute after:inset-0"
                    >
                      {a.name}
                    </Link>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {a.category} · {a.engine}
                    {a.open_notes
                      ? ` · ${t("assetsPage.openNotes", { count: a.open_notes })}`
                      : ""}
                    {a.derived_from
                      ? ` · ${t("assetsPage.variationOf", { asset: a.derived_from.asset })}`
                      : ""}
                  </p>
                  <div className="flex flex-wrap gap-1">
                    <LevelBadge level={a.latest_version?.level ?? "draft"} />
                    <LicenceBadge classification={a.latest_version?.licence} />
                    {statusOf(a) !== "completed" &&
                    statusOf(a) !== "planned" ? (
                      <StatusBadge status={statusOf(a)} />
                    ) : null}
                  </div>
                  {data?.publish_to && a.packaged ? (
                    // Above the card's own link, which covers it.
                    <div className="relative z-10">
                      <PublishButton
                        asset={a.id}
                        version={a.packaged}
                        published={a.published}
                        onPublished={reload}
                      />
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            )
          })}
        </div>
      ) : null}

      {view === "list" && assets.length > 0 ? (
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
              {data?.publish_to ? (
                <TableHead>{t("assetsPage.game")}</TableHead>
              ) : null}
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
                {data?.publish_to ? (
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
