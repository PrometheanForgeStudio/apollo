"use client";

import { Box, FileText, Music, File as FileIcon, ExternalLink, FolderOpen } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { fileKind, fileUrl, formatBytes } from "@/lib/files";
import { cn } from "@/lib/utils";
import dynamic from "next/dynamic";

// Light plain three.js viewer for quick previews; ModelViewerThree (fiber) has the debug tools.
const GlbView = dynamic(() => import("@/components/studio/glb-view").then((m) => m.GlbView), {
  ssr: false,
  loading: () => <div className="checker h-[70vh] animate-pulse rounded-lg" />,
});

function TextFile({ path, markdown }: { path: string; markdown?: boolean }) {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    fetch(fileUrl(path))
      .then((r) => r.text())
      .then((t) => setText(t.length > 400_000 ? t.slice(0, 400_000) + "\n…" : t));
  }, [path]);
  if (text === null) return <div className="h-40 animate-pulse rounded-lg bg-muted" />;
  if (markdown)
    return (
      <div className="prose prose-invert prose-sm max-w-none rounded-lg bg-muted/40 p-4 [&_img]:max-w-full">
        <Markdown>{text}</Markdown>
      </div>
    );
  return <pre className="max-h-[70vh] overflow-auto rounded-lg bg-muted/40 p-4 font-mono text-xs whitespace-pre-wrap">{text}</pre>;
}

/** The file shown at full size: picture, turnable model, player, or text. */
export function FileView({ path, className }: { path: string; className?: string }) {
  const kind = fileKind(path);
  const url = fileUrl(path);
  switch (kind) {
    case "image":
      // eslint-disable-next-line @next/next/no-img-element
      return <img src={url} alt={path} className={cn("checker mx-auto max-h-[75vh] rounded-lg object-contain", className)} />;
    case "model":
      return <GlbView src={url} className={cn("h-[70vh]", className)} />;
    case "audio":
      return <audio src={url} controls className="w-full" />;
    case "video":
      return <video src={url} controls className={cn("max-h-[75vh] w-full rounded-lg", className)} />;
    case "markdown":
      return <TextFile path={path} markdown />;
    case "json":
    case "text":
      return <TextFile path={path} />;
    default:
      return (
        <p className="text-sm text-muted-foreground">
          No preview for this kind of file. <a className="underline" href={url}>Download it</a>.
        </p>
      );
  }
}

/** A small tile for a file; click to open it large. */
export function FileTile({
  path,
  size,
  caption,
  className,
  onOpen,
}: {
  path: string;
  size?: number;
  caption?: string;
  className?: string;
  onOpen?: (path: string) => void;
}) {
  const kind = fileKind(path);
  const name = path.split("/").pop()!;
  const icon =
    kind === "model" ? <Box className="size-8" /> : kind === "audio" ? <Music className="size-8" /> : kind === "markdown" || kind === "text" || kind === "json" ? <FileText className="size-8" /> : <FileIcon className="size-8" />;
  return (
    <button
      type="button"
      onClick={() => onOpen?.(path)}
      className={cn("group flex flex-col overflow-hidden rounded-lg border bg-card text-left transition hover:border-primary/60", className)}
    >
      <div className="checker flex aspect-square items-center justify-center overflow-hidden text-muted-foreground">
        {kind === "image" ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={fileUrl(path)} alt={name} loading="lazy" className="size-full object-contain transition group-hover:scale-[1.03]" />
        ) : (
          icon
        )}
      </div>
      <div className="min-w-0 px-2 py-1.5">
        <div className="truncate text-xs font-medium" title={path}>{caption ?? name}</div>
        {size !== undefined && <div className="text-[10px] text-muted-foreground">{formatBytes(size)}</div>}
      </div>
    </button>
  );
}

/** A dialog that shows one file large, with links to its folder and to the raw file. */
export function FileDialog({ path, onClose, actions }: { path: string | null; onClose: () => void; actions?: React.ReactNode }) {
  const folder = path?.split("/").slice(0, -1).join("/");
  return (
    <Dialog open={!!path} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle className="truncate font-mono text-sm">{path?.split("/").pop()}</DialogTitle>
          <DialogDescription className="truncate font-mono text-xs">{path}</DialogDescription>
        </DialogHeader>
        {path && <FileView path={path} />}
        <div className="flex flex-wrap gap-2">
          {folder && (
            <Button variant="outline" size="sm" asChild>
              <Link href={`/library?dir=${encodeURIComponent(folder)}`} onClick={onClose}>
                <FolderOpen /> Open folder
              </Link>
            </Button>
          )}
          {path && (
            <Button variant="outline" size="sm" asChild>
              <a href={fileUrl(path)} target="_blank" rel="noreferrer">
                <ExternalLink /> Raw file
              </a>
            </Button>
          )}
          {actions}
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Tiles for many files, each opening in the dialog. */
export function FileGrid({ files, className, empty }: { files: { path: string; size?: number; caption?: string }[]; className?: string; empty?: string }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!files.length) return empty ? <p className="text-sm text-muted-foreground">{empty}</p> : null;
  return (
    <>
      <div className={cn("grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-3", className)}>
        {files.map((f) => (
          <FileTile key={f.path} path={f.path} size={f.size} caption={f.caption} onOpen={setOpen} />
        ))}
      </div>
      <FileDialog path={open} onClose={() => setOpen(null)} />
    </>
  );
}
