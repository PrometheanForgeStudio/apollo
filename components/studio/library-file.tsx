"use client";

import { Download } from "lucide-react";
import { useEffect, useState } from "react";
import { ModelView } from "@/components/studio/model-view";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { formatBytes } from "@/lib/files";

/** A library file opened from an asset page: a model to turn, a picture, or text (logs, JSON, Markdown). */
export function LibraryFileDialog({ file, onClose }: { file: { name: string; url: string } | null; onClose: () => void }) {
  const ext = file?.name.split(".").pop()?.toLowerCase() ?? "";
  const [text, setText] = useState<{ url: string; body: string } | null>(null);
  const isText = ["log", "json", "md", "txt"].includes(ext);
  useEffect(() => {
    if (!file || !isText) return;
    let cancelled = false;
    fetch(file.url)
      .then((r) => (r.ok ? r.text() : `Could not read the file (${r.status})`))
      .then((t) => !cancelled && setText({ url: file.url, body: t.length > 400_000 ? t.slice(0, 400_000) + "\n…" : t }));
    return () => {
      cancelled = true;
    };
  }, [file, isText]);
  const body = text && file && text.url === file.url ? text.body : null;
  return (
    <Dialog open={!!file} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle className="truncate font-mono text-sm">{file?.name.split("/").pop()}</DialogTitle>
          <DialogDescription className="truncate font-mono text-xs">{file?.name}</DialogDescription>
        </DialogHeader>
        {file && ext === "glb" && <ModelView src={file.url} className="h-[65vh]" />}
        {file && ["png", "jpg", "jpeg", "webp"].includes(ext) && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={file.url} alt={file.name} className="checker mx-auto max-h-[70vh] rounded-lg object-contain" />
        )}
        {file && isText && (
          body === null ? <div className="h-40 animate-pulse rounded-lg bg-muted" /> :
          <pre className="max-h-[65vh] overflow-auto rounded-lg bg-muted/40 p-4 font-mono text-xs whitespace-pre-wrap">{body}</pre>
        )}
        {file && (
          <div className="flex justify-end">
            <Button asChild variant="outline" size="sm"><a href={file.url} download={file.name.split("/").pop()}><Download /> Download</a></Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** The files of a package, each opening in the dialog. */
export function LibraryFileList({ files, onOpen }: { files: { name: string; url: string; bytes: number }[]; onOpen: (f: { name: string; url: string }) => void }) {
  return (
    <ul className="divide-y rounded-lg border text-sm">
      {files.map((f) => (
        <li key={f.url} className="flex items-center gap-3 px-3 py-2">
          <button type="button" className="min-w-0 flex-1 truncate text-left font-mono text-xs hover:underline" onClick={() => onOpen(f)}>{f.name}</button>
          <span className="text-xs text-muted-foreground">{formatBytes(f.bytes)}</span>
          <a href={f.url} download={f.name.split("/").pop()} className="text-muted-foreground hover:text-foreground" aria-label={`Download ${f.name}`}><Download className="size-4" /></a>
        </li>
      ))}
    </ul>
  );
}
