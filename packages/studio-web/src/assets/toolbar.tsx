"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import {
  ToggleGroup,
  ToggleGroupItem,
} from "@workspace/ui/components/toggle-group"
import { Choice } from "@workspace/studio-web/ui"
import type { AssetSummary } from "@workspace/studio-web/types/assets"
import { FILTERS, type Filter } from "@workspace/studio-web/assets/filters"

export function AssetToolbar({
  searched,
  query,
  setQuery,
  filter,
  setFilter,
  sort,
  setSort,
  view,
  setView,
}: {
  /** What the search lets through, counted per filter. */
  searched: AssetSummary[]
  query: string
  setQuery: (query: string) => void
  filter: Filter
  setFilter: (filter: Filter) => void
  sort: string
  setSort: (sort: string) => void
  view: string
  setView: (view: string) => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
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
  )
}
