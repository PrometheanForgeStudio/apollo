"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import dynamic from "next/dynamic"
import Markdown from "react-markdown"
import { BoxIcon, FileIcon, FileTextIcon, MusicIcon } from "lucide-react"

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { cn } from "@workspace/ui/lib/utils"

import { formatBytes } from "@/lib/format"
import { fileUrl } from "@/lib/studio/api"
import "./studio.css"

export const GlbView = dynamic(
  () => import("@workspace/viewer/glb-view").then((m) => m.GlbView),
  {
    ssr: false,
    loading: () => <Skeleton className="h-[60vh] w-full" />,
  }
)

/** A file to show: its name (which says what kind it is) and where to fetch it. */
export type Shown = { name: string; url: string; bytes?: number }

const KINDS: [string, RegExp][] = [
  ["image", /\.(png|jpe?g|webp|gif|svg)$/i],
  ["model", /\.(glb|gltf)$/i],
  ["audio", /\.(wav|mp3|ogg|flac)$/i],
  ["video", /\.(mp4|webm|mov)$/i],
  ["markdown", /\.md$/i],
  ["text", /\.(json|txt|log|py|csv|ink|ya?ml|ini|sh)$/i],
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
  const { t } = useTranslation("studio")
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
  const { t } = useTranslation("studio")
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
  const { t } = useTranslation("studio")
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

/** Tiles for many files, each opening large. */
export function FileGrid({
  files,
  empty,
  className,
}: {
  files: Shown[]
  empty?: string
  className?: string
}) {
  const [open, setOpen] = React.useState<Shown | null>(null)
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
        {files.map((file) => {
          const kind = fileKind(file.name)
          const Icon =
            kind === "model"
              ? BoxIcon
              : kind === "audio"
                ? MusicIcon
                : kind === "text" || kind === "markdown"
                  ? FileTextIcon
                  : FileIcon
          return (
            <button
              key={file.url}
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
                ) : (
                  <Icon className="size-8" />
                )}
              </div>
              <div className="min-w-0 px-2 py-1.5">
                <div className="truncate text-xs font-medium" title={file.name}>
                  {file.name.split("/").pop()}
                </div>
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
      <FileDialog file={open} onClose={() => setOpen(null)} />
    </>
  )
}
