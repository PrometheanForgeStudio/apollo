"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import dynamic from "next/dynamic"
import Markdown from "react-markdown"
import {
  BoxIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  FileIcon,
  FileTextIcon,
  MusicIcon,
  VideoIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { cn } from "@workspace/ui/lib/utils"

import { formatBytes } from "@workspace/app-shell/lib/format"
import { fileUrl } from "@workspace/studio-web/api"
import "./files.css"

export const GlbView = dynamic(
  () => import("@workspace/viewer/glb-view").then((m) => m.GlbView),
  {
    ssr: false,
    loading: () => <Skeleton className="h-[60vh] w-full" />,
  }
)

/** A file to show: its name (which says what kind it is) and where to fetch it. */
export type Shown = {
  name: string
  url: string
  bytes?: number
  /** A tile's title and a line under it, when the file's name says too little. */
  label?: string
  note?: string
}

const KINDS: [string, RegExp][] = [
  ["image", /\.(png|jpe?g|webp|gif|svg)$/i],
  ["model", /\.(glb|gltf)$/i],
  ["audio", /\.(wav|mp3|ogg|flac)$/i],
  ["video", /\.(mp4|webm|mov)$/i],
  ["markdown", /\.md$/i],
  ["text", /\.(json|txt|log|py|csv|ink|ya?ml|ini|sh|tres|tscn|gd)$/i],
]
export const fileKind = (name: string) =>
  KINDS.find(([, re]) => re.test(name))?.[0] ?? "other"

/** A file under source-assets or the game repository's readable folders. */
export const repoFile = (path: string, bytes?: number): Shown => ({
  name: path,
  url: fileUrl(path),
  bytes,
})

function TextFile({ url, markdown }: { url: string; markdown: boolean }) {
  const { t } = useTranslation("studioWeb")
  const [loaded, setLoaded] = React.useState<{ url: string; text: string }>()
  React.useEffect(() => {
    let cancelled = false
    fetch(url)
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.statusText))))
      .catch((e: Error) => t("filePreview.readFailed", { message: e.message }))
      .then(
        (t) =>
          !cancelled &&
          setLoaded({
            url,
            text: t.length > 400_000 ? `${t.slice(0, 400_000)}\n…` : t,
          })
      )
    return () => {
      cancelled = true
    }
  }, [url, t])
  if (loaded?.url !== url) return <Skeleton className="h-40 w-full" />
  if (markdown) {
    return (
      <div className="prose prose-sm dark:prose-invert max-w-none rounded-lg bg-muted/40 p-4">
        <Markdown>{loaded.text}</Markdown>
      </div>
    )
  }
  return (
    <pre className="max-h-[70vh] overflow-auto rounded-lg bg-muted/40 p-4 font-mono text-xs whitespace-pre-wrap">
      {loaded.text}
    </pre>
  )
}

export function FileView({ file }: { file: Shown }) {
  const { t } = useTranslation("studioWeb")
  switch (fileKind(file.name)) {
    case "image":
      // eslint-disable-next-line @next/next/no-img-element
      return (
        <img
          src={file.url}
          alt={file.name}
          className="checker mx-auto max-h-[75vh] rounded-lg object-contain"
        />
      )
    case "model":
      return <GlbView src={file.url} className="h-[65vh]" />
    case "audio":
      return <audio src={file.url} controls className="w-full" />
    case "video":
      return (
        <video
          src={file.url}
          controls
          className="max-h-[75vh] w-full rounded-lg"
        />
      )
    case "markdown":
      return <TextFile url={file.url} markdown />
    case "text":
      return <TextFile url={file.url} markdown={false} />
    default:
      return (
        <p className="text-sm text-muted-foreground">
          {t("filePreview.noPreview")}
        </p>
      )
  }
}

export function FileDialog({
  file,
  onClose,
}: {
  file: Shown | null
  onClose: () => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <Dialog open={!!file} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle className="truncate font-mono text-sm">
            {file?.name.split("/").pop()}
          </DialogTitle>
          <DialogDescription className="truncate font-mono text-xs">
            {file?.name}
          </DialogDescription>
        </DialogHeader>
        {file ? <FileView file={file} /> : null}
        {file ? (
          <a
            href={file.url}
            target="_blank"
            rel="noreferrer"
            className="text-sm underline underline-offset-4"
          >
            {t("filePreview.openRaw")}
          </a>
        ) : null}
      </DialogContent>
    </Dialog>
  )
}

/** Drawn once a session: a version's files are never rewritten, and others change size. */
const pictures = new Map<string, Promise<string>>()

/** A picture of a model for its tile, made when the tile first comes into view. */
export function ModelThumbnail({
  url,
  bytes,
}: {
  url: string
  bytes?: number
}) {
  const box = React.useRef<HTMLDivElement>(null)
  const key = `${url} ${bytes ?? ""}`
  const [drawn, setDrawn] = React.useState<{ key: string; src: string }>()
  React.useEffect(() => {
    let gone = false
    const seen = new IntersectionObserver(([entry]) => {
      if (!entry?.isIntersecting) return
      seen.disconnect()
      let picture = pictures.get(key)
      if (!picture) {
        picture = import("@workspace/viewer/three-view").then((m) =>
          m.renderShot(url, undefined, null, true)
        )
        pictures.set(key, picture)
      }
      picture.then(
        (src) => !gone && setDrawn({ key, src }),
        // The icon stays, and the next tile to show it tries again.
        () => pictures.delete(key)
      )
    })
    seen.observe(box.current!)
    return () => {
      gone = true
      seen.disconnect()
    }
  }, [key, url])
  return (
    <div ref={box} className="flex size-full items-center justify-center">
      {drawn?.key === key ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={drawn.src} alt="" className="size-full object-contain" />
      ) : (
        <BoxIcon className="size-8" />
      )}
    </div>
  )
}

/** Tiles for many files, each opening large. */
export function FileGrid({
  files,
  empty,
  className,
  pageSize,
}: {
  files: Shown[]
  empty?: string
  className?: string
  /** How many tiles to a page. All of them on one unless said. */
  pageSize?: number
}) {
  const { t } = useTranslation("studioWeb")
  const [open, setOpen] = React.useState<Shown | null>(null)
  const [page, setPage] = React.useState(0)
  const size = pageSize ?? files.length
  const pages = Math.ceil(files.length / size)
  // The files may have become fewer since the page was turned.
  const at = Math.min(page, pages - 1)
  if (!files.length)
    return empty ? (
      <p className="text-sm text-muted-foreground">{empty}</p>
    ) : null
  return (
    <>
      <div
        className={cn(
          "grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-3",
          className
        )}
      >
        {files.slice(at * size, (at + 1) * size).map((file, i) => {
          const kind = fileKind(file.name)
          const Icon =
            kind === "audio"
              ? MusicIcon
              : kind === "video"
                ? VideoIcon
                : kind === "text" || kind === "markdown"
                  ? FileTextIcon
                  : FileIcon
          return (
            <button
              key={`${i} ${file.url}`}
              type="button"
              onClick={() => setOpen(file)}
              className="flex flex-col overflow-hidden rounded-lg border bg-card text-left hover:border-primary/60"
            >
              <div className="checker flex aspect-square items-center justify-center overflow-hidden text-muted-foreground">
                {kind === "image" ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={file.url}
                    alt=""
                    loading="lazy"
                    className="size-full object-contain"
                  />
                ) : kind === "model" ? (
                  <ModelThumbnail url={file.url} bytes={file.bytes} />
                ) : (
                  <Icon className="size-8" />
                )}
              </div>
              <div className="min-w-0 px-2 py-1.5">
                <div className="truncate text-xs font-medium" title={file.name}>
                  {file.label || file.name.split("/").pop()}
                </div>
                {file.note ? (
                  <div className="truncate text-[10px] text-muted-foreground">
                    {file.note}
                  </div>
                ) : null}
                {file.bytes !== undefined ? (
                  <div className="text-[10px] text-muted-foreground">
                    {formatBytes(file.bytes)}
                  </div>
                ) : null}
              </div>
            </button>
          )
        })}
      </div>
      {pages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <Button
            variant="outline"
            size="icon-sm"
            aria-label={t("filePreview.previousPage")}
            disabled={at === 0}
            onClick={() => setPage(at - 1)}
          >
            <ChevronLeftIcon />
          </Button>
          <span className="text-sm tabular-nums" aria-live="polite">
            {t("filePreview.page", { current: at + 1, total: pages })}
          </span>
          <Button
            variant="outline"
            size="icon-sm"
            aria-label={t("filePreview.nextPage")}
            disabled={at === pages - 1}
            onClick={() => setPage(at + 1)}
          >
            <ChevronRightIcon />
          </Button>
        </div>
      )}
      <FileDialog file={open} onClose={() => setOpen(null)} />
    </>
  )
}
