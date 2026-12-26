"use client"

import * as React from "react"
import Link from "next/link"
import { PackageIcon, PlusIcon, Trash2Icon } from "lucide-react"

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
import { MarketSearch } from "@/components/studio/market"
import { ProjectModels } from "@/components/studio/project-models"
import { PublishButton } from "@/components/studio/publish-button"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import type { AssetSummary } from "@/lib/studio/types"

const FILTERS: [string, (a: AssetSummary) => boolean][] = [
  ["All", () => true],
  ["Exported", (a) => a.latest_version?.level === "exported"],
  [
    "Needs work",
    (a) =>
      ["failed", "cancelled", "rejected"].includes(
        a.latest_version?.status ?? ""
      ),
  ],
  ["Running", (a) => a.latest_version?.status === "running"],
  [
    "Rights unknown",
    (a) => (a.latest_version?.licence ?? "unknown") === "unknown",
  ],
  ["With open notes", (a) => (a.open_notes ?? 0) > 0],
  ["Waiting for you", (a) => a.latest_version?.status === "awaiting-approval"],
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
  const { data, error, reload } = useStudio<{
    library: string
    publish_to: string | null
    assets: AssetSummary[]
  }>("/assets", 6000)
  const [query, setQuery] = React.useState("")
  const [filter, setFilter] = React.useState("All")
  const [view, setView] = React.useState("grid")
  const [selected, setSelected] = React.useState<string[]>([])
  const [deleting, setDeleting] = React.useState<string[] | null>(null)

  const all = data?.assets ?? []
  const test = FILTERS.find(([label]) => label === filter)?.[1] ?? (() => true)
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
        title="Assets"
        description={
          data?.publish_to ? (
            <>
              {all.length} assets · published to {data.publish_to}/ ·{" "}
              <Link
                href="/settings/project/"
                className="underline underline-offset-4"
              >
                change
              </Link>
            </>
          ) : data ? (
            `${all.length} assets · library: ${data.library}`
          ) : (
            "The asset library"
          )
        }
      >
        {chosen.length > 0 ? (
          <Button variant="destructive" onClick={() => setDeleting(chosen)}>
            <Trash2Icon data-icon="inline-start" /> Delete {chosen.length}
          </Button>
        ) : null}
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/assets/batch/" />}
        >
          Batches
        </Button>
        <ProjectModels />
        <MarketSearch />
        <Button nativeButton={false} render={<Link href="/assets/new/" />}>
          <PlusIcon data-icon="inline-start" /> New asset
        </Button>
      </PageTitle>

      <div className="flex flex-wrap items-center gap-2">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search name, category, brief, tags"
          className="w-72"
          aria-label="Search assets"
        />
        <ToggleGroup
          value={[filter]}
          onValueChange={(v) => v[0] && setFilter(String(v[0]))}
          variant="outline"
          size="sm"
          className="max-w-full flex-wrap"
        >
          {FILTERS.map(([label, matches]) => (
            <ToggleGroupItem key={label} value={label}>
              {label}{" "}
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
              { value: "updated", label: "Recent first" },
              { value: "name", label: "By name" },
              { value: "notes", label: "Most notes" },
              { value: "heaviest", label: "Heaviest" },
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
          <ToggleGroupItem value="grid">Grid</ToggleGroupItem>
          <ToggleGroupItem value="list">List</ToggleGroupItem>
        </ToggleGroup>
      </div>

      <Problem error={error} />
      {!data && !error ? <Muted>Loading the library…</Muted> : null}
      {data && assets.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
            <PackageIcon className="size-8 text-muted-foreground" />
            <Muted>
              {all.length === 0
                ? "No assets yet. Start with a 3D prop: a Blender recipe, a KILN model, a picture through Pixal3D, or a GLB you already have."
                : "No assets match."}
            </Muted>
          </CardContent>
        </Card>
      ) : null}

      {view === "grid" && assets.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {assets.map((a) => {
            const thumbnail = a.latest_version?.thumbnail
            return (
              <Card key={a.id} className="relative pt-0">
                <div className="checker aspect-[4/3] overflow-hidden rounded-t-xl">
                  {thumbnail && a.latest ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={versionUrl(a.id, a.latest, thumbnail.path)}
                      alt=""
                      className="size-full object-contain"
                    />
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
                      aria-label={`Select ${a.name}`}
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
                      ? ` · ${a.open_notes} open note${a.open_notes === 1 ? "" : "s"}`
                      : ""}
                    {a.derived_from
                      ? ` · variation of ${a.derived_from.asset}`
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
                  aria-label="Select all"
                />
              </TableHead>
              <TableHead>Name</TableHead>
              <TableHead>Category · engine</TableHead>
              <TableHead>Level</TableHead>
              <TableHead>Licence</TableHead>
              <TableHead>Status</TableHead>
              {data?.publish_to ? <TableHead>Game</TableHead> : null}
            </TableRow>
          </TableHeader>
          <TableBody>
            {assets.map((a) => (
              <TableRow key={a.id}>
                <TableCell>
                  <Checkbox
                    checked={chosen.includes(a.id)}
                    onCheckedChange={(on) => toggle(a.id, on === true)}
                    aria-label={`Select ${a.name}`}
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
        title={`Delete ${deleting?.length === 1 ? "this asset" : `${deleting?.length} assets`}?`}
        description={`${deleting?.join(", ")}: every version and file is removed from the library. This cannot be undone. Packages already copied into your game stay.`}
        action="Delete"
        destructive
        onClose={() => setDeleting(null)}
        onConfirm={async () => {
          try {
            for (const id of deleting ?? [])
              await studio(`/assets/${id}`, { method: "DELETE" })
            done("Deleted")
          } finally {
            setSelected([])
            reload()
          }
        }}
      />
    </div>
  )
}
