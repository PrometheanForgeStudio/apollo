"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import Link from "next/link"
import { ZoomInIcon, ZoomOutIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"

import { FileTree } from "@workspace/chat/elements/file-tree"
import { assetHref, useStudio, versionUrl } from "@workspace/studio-web/api"
import { FileView, GlbView, fileKind } from "@workspace/studio-web/files/file-preview"

/** A picture to fit the space, or at full size to look closely. */
export function ImageView({ src, alt }: { src: string; alt: string }) {
  const { t } = useTranslation("studioWeb")
  const [full, setFull] = React.useState(false)
  return (
    <div className="relative">
      <div className="checker max-h-96 overflow-auto rounded-lg">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={src}
          alt={alt}
          className={full ? "max-w-none" : "mx-auto max-h-96 object-contain"}
        />
      </div>
      <Button
        variant="secondary"
        size="icon-sm"
        className="absolute top-2 right-2"
        aria-label={t(full ? "assetFiles.fit" : "assetFiles.fullSize")}
        aria-pressed={full}
        onClick={() => setFull(!full)}
      >
        {full ? <ZoomOutIcon /> : <ZoomInIcon />}
      </Button>
    </div>
  )
}

/** One file of a version, shown by its kind: model, picture, sound, video. */
export function VersionFile({
  asset,
  version,
  path,
  updated,
}: {
  asset: string
  version: string
  path: string
  /** The time in the address loads a rewritten file again. */
  updated?: number
}) {
  const url = `${versionUrl(asset, version, path)}${updated ? `&t=${updated}` : ""}`
  const kind = fileKind(path)
  if (kind === "model") return <GlbView src={url} className="h-80" />
  if (kind === "image") return <ImageView src={url} alt={path} />
  return <FileView file={{ name: path, url }} />
}

export type Listed = {
  asset?: string
  name?: string
  version?: string
  files?: { path: string; updated: number }[]
}

/** A version's files: the one picked, and a tree to pick another. */
export function AssetFiles({ listed }: { listed: Listed }) {
  const { t } = useTranslation("studioWeb")
  const [picked, setPicked] = React.useState<string>()
  const { asset, version, files } = listed
  if (!asset || !version || !files?.length)
    return (
      <p className="text-sm text-muted-foreground">{t("assetFiles.empty")}</p>
    )
  const file =
    files.find((f) => f.path === picked) ??
    files.find((f) => fileKind(f.path) === "model") ??
    files[0]!
  return (
    <>
      <Link
        href={assetHref(asset, { version })}
        className="truncate text-sm font-medium underline-offset-4 hover:underline"
      >
        {listed.name} {version}
      </Link>
      <VersionFile
        asset={asset}
        version={version}
        path={file.path}
        updated={file.updated}
      />
      <FileTree
        paths={files.map((f) => f.path).sort()}
        selected={file.path}
        onSelect={setPicked}
      />
    </>
  )
}

export function VersionFiles({
  asset,
  version,
}: {
  asset: string
  version: string
}) {
  const query = new URLSearchParams({ asset, version })
  const { data, error } = useStudio<Listed>(`/preview/files?${query}`)
  if (error) return <p className="text-sm text-destructive">{error}</p>
  return data ? <AssetFiles listed={data} /> : null
}
