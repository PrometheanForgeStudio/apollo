"use client";

import { Folder } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { FileDialog, FileTile } from "@/components/file-preview";
import { PageHeader } from "@/components/page-header";
import { Breadcrumb, BreadcrumbItem, BreadcrumbLink, BreadcrumbList, BreadcrumbSeparator } from "@/components/ui/breadcrumb";
import { Input } from "@/components/ui/input";
import { usePoll } from "@/hooks/use-poll";
import type { Entry } from "@/lib/server/browse";

function Browser() {
  const params = useSearchParams();
  const dir = params.get("dir") ?? "";
  const project = params.get("project") ?? "";
  const proj = project ? `&project=${project}` : "";
  const { data, error } = usePoll<{ path: string; entries: Entry[] }>(`/api/browse?dir=${encodeURIComponent(dir)}${proj}`, 6000);
  const [open, setOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const parts = dir ? dir.split("/") : [];
  const q = filter.toLowerCase();
  const entries = (data?.entries ?? []).filter((e) => !q || e.name.toLowerCase().includes(q));
  const folders = entries.filter((e) => e.dir);
  const files = entries.filter((e) => !e.dir);

  return (
    <div className="grid gap-4 p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink asChild>
                <Link href={`/library${project ? `?project=${project}` : ""}`}>Library</Link>
              </BreadcrumbLink>
            </BreadcrumbItem>
            {parts.map((p, i) => (
              <span key={i} className="contents">
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbLink asChild>
                    <Link href={`/library?dir=${encodeURIComponent(parts.slice(0, i + 1).join("/"))}${proj}`}>{p}</Link>
                  </BreadcrumbLink>
                </BreadcrumbItem>
              </span>
            ))}
          </BreadcrumbList>
        </Breadcrumb>
        <Input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter this folder" className="ml-auto max-w-60" />
      </div>
      {error && <p className="text-sm text-red-300">{error}</p>}
      {folders.length > 0 && (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-2">
          {folders.map((f) => (
            <Link key={f.path} href={`/library?dir=${encodeURIComponent(f.path)}${proj}`} className="flex items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm hover:border-primary/50">
              <Folder className="size-4 shrink-0 text-primary" />
              <span className="truncate">{f.name}</span>
            </Link>
          ))}
        </div>
      )}
      {files.length > 0 && (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3">
          {files.map((f) => <FileTile key={f.path} path={f.path} size={f.size} onOpen={setOpen} />)}
        </div>
      )}
      {data && !entries.length && <p className="text-sm text-muted-foreground">Empty.</p>}
      <FileDialog path={open} onClose={() => setOpen(null)} />
    </div>
  );
}

export default function LibraryPage() {
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  return (
    <>
      <PageHeader title="Library" description="Source assets, concepts, models, sounds and docs. Pictures, GLBs and audio open in place" />
      <Suspense>
        <Browser />
      </Suspense>
    </>
  );
}
