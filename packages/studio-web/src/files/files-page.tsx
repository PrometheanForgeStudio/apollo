"use client"

import * as React from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { FolderIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbSeparator,
} from "@workspace/ui/components/breadcrumb"
import { Input } from "@workspace/ui/components/input"

import { Muted, PageTitle, Problem } from "@workspace/studio-web/ui"
import { FileGrid, repoFile } from "@workspace/studio-web/files/file-preview"
import { useStudio } from "@workspace/studio-web/api"
import type { FileEntry } from "@workspace/studio-web/types/projects"

const folderHref = (path: string) => `/files/?dir=${encodeURIComponent(path)}`

function Browser({ roots }: { roots: string[] }) {
  const { t } = useTranslation("studioWeb")
  const dir = useSearchParams().get("dir") ?? ""
  const { data, error } = useStudio<FileEntry[]>(
    `/files?dir=${encodeURIComponent(dir)}`,
    6000
  )
  const [filter, setFilter] = React.useState("")
  const entries = (data ?? []).filter((e) =>
    e.name.toLowerCase().includes(filter.toLowerCase())
  )
  // A root may be a path of several folders, shown as one step.
  const root = roots.find((r) => dir === r || dir.startsWith(`${r}/`))
  const parts = root
    ? [root, ...dir.slice(root.length).split("/").filter(Boolean)]
    : []
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink render={<Link href="/files/" />}>
                {t("filesPage.title")}
              </BreadcrumbLink>
            </BreadcrumbItem>
            {parts.map((part, i) => (
              <React.Fragment key={parts.slice(0, i + 1).join("/")}>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbLink
                    render={
                      <Link
                        href={folderHref(parts.slice(0, i + 1).join("/"))}
                      />
                    }
                  >
                    {part}
                  </BreadcrumbLink>
                </BreadcrumbItem>
              </React.Fragment>
            ))}
          </BreadcrumbList>
        </Breadcrumb>
        <Input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder={t("filesPage.filter")}
          aria-label={t("filesPage.filter")}
          className="ml-auto max-w-60"
        />
      </div>
      <Problem error={error} />
      <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-2">
        {entries
          .filter((e) => e.kind === "dir")
          .map((f) => (
            <Link
              key={f.path}
              href={folderHref(f.path)}
              className="flex items-center gap-2 rounded-lg border bg-card px-3 py-2 text-sm hover:border-primary/60"
            >
              <FolderIcon className="size-4 shrink-0 text-primary" />
              <span className="truncate">{f.name}</span>
            </Link>
          ))}
      </div>
      <FileGrid
        files={entries
          .filter((e) => e.kind !== "dir")
          .map((e) => repoFile(e.path, e.size))}
      />
      {data && !entries.length ? (
        <Muted>{dir ? t("filesPage.empty") : t("filesPage.noFolders")}</Muted>
      ) : null}
    </div>
  )
}

/** The project's readable folders. `roots` are the ones the server lists. */
export function FilesPage({
  roots,
  description,
}: {
  roots: string[]
  description: string
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("filesPage.title")}
        description={description}
      />
      <React.Suspense>
        <Browser roots={roots} />
      </React.Suspense>
    </div>
  )
}
