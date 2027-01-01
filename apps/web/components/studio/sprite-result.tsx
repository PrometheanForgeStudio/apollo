"use client"

import { formatBytes } from "@workspace/app-shell/lib/format"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"

/** The stages that make 2D pictures: sprites, a tileset, a material's maps. */
const PICTURES = /^(sprites|tiles|maps):/
/** A drawing from SVG, whatever its node is called. */
const DRAWING = /:drawing$/

/** The pictures of a 2D version: each sprite or map, then the atlas. */
export const spritesOf = (v: VersionRecord | null | undefined) =>
  Object.entries(v?.artifacts ?? {})
    .filter(
      ([key, a]) =>
        (PICTURES.test(key) || DRAWING.test(key)) && a.kind === "image.png"
    )
    .sort(
      ([a], [b]) =>
        Number(a.endsWith(":atlas")) - Number(b.endsWith(":atlas")) ||
        a.localeCompare(b)
    )

/** The SVG files of a 2D version, the assembled one first. */
const svgsOf = (v: VersionRecord) =>
  Object.entries(v.artifacts)
    .filter(
      ([key, a]) =>
        (key.startsWith("sprites:") || key.endsWith(":vector")) &&
        a.kind === "image.svg"
    )
    .sort(
      ([a], [b]) =>
        Number(b === "sprites:assembled_svg") -
          Number(a === "sprites:assembled_svg") || a.localeCompare(b)
    )

export function SpriteResult({
  asset,
  record,
}: {
  asset: string
  record: VersionRecord
}) {
  const sprites = spritesOf(record)
  const svgs = svgsOf(record)
  // Real pixel art is small; enlarge it with hard edges instead of blurring it.
  const pixel = record.params.style === "pixel"
  return (
    <div className="grid gap-2">
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {sprites.map(([key, a]) => {
          const name = key.replace(PICTURES, "").replace(DRAWING, "")
          const url = versionUrl(asset, record.version, a.path)
          return (
            <li
              key={key}
              className={
                name === "atlas" && sprites.length > 2
                  ? "col-span-full grid min-w-0 gap-1"
                  : "grid min-w-0 gap-1"
              }
            >
              <a
                href={url}
                target="_blank"
                rel="noreferrer"
                className="checker relative block aspect-square rounded-lg"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={url}
                  alt={name}
                  className={`absolute inset-2 h-[calc(100%-1rem)] w-[calc(100%-1rem)] ${pixel ? "object-contain [image-rendering:pixelated]" : "object-scale-down"}`}
                />
              </a>
              <span className="text-center font-mono text-xs text-muted-foreground">
                {name} · {formatBytes(a.bytes)}
              </span>
            </li>
          )
        })}
      </ul>
      {svgs.length ? (
        <p className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
          {svgs.map(([key, a]) => (
            <a
              key={key}
              href={versionUrl(asset, record.version, a.path)}
              target="_blank"
              rel="noreferrer"
              className="font-mono underline underline-offset-4"
            >
              {key.slice("sprites:".length, -"_svg".length)}.svg
            </a>
          ))}
        </p>
      ) : null}
    </div>
  )
}
