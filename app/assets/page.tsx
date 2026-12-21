"use client";

import { Box, Plus, Search, Trash2, List, Grid, X, Loader2 } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { AssetCard } from "@/components/studio/asset-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import { cn } from "@/lib/utils";
import type { AssetSummary } from "@/lib/studio-types";

const FILTERS: { label: string; test: (a: AssetSummary) => boolean }[] = [
  { label: "All", test: () => true },
  { label: "Exported", test: (a) => a.latest_version?.level === "exported" },
  { label: "Needs work", test: (a) => !!a.latest_version && ["failed", "cancelled"].includes(a.latest_version.status) },
  { label: "Running", test: (a) => a.latest_version?.status === "running" },
  { label: "Rights unknown", test: (a) => a.latest_version?.licence === "unknown" },
];

const VIEWS = [
  { id: "grid", label: "Grid", icon: Grid },
  { id: "table", label: "List", icon: List },
] as const;

type View = (typeof VIEWS)[number]["id"];

export default function AssetsPage() {
  const url = useProjectUrl();
  const { data, error, reload } = usePoll<{ library: string; assets: AssetSummary[] }>(url("/api/assets"), 6000);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState(0);
  const [view, setView] = useState<View>("grid");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleting, setDeleting] = useState<Set<string>>(new Set());
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmTarget, setConfirmTarget] = useState<string | null>(null);
  const [confirmTargets, setConfirmTargets] = useState<string[]>([]);

  // Optimistically removed ids: cards vanish immediately on delete, then sync with the server.
  // Only ever holds assets the server confirmed deleted, so no cleanup effect is needed.
  const [locallyDeleted, setLocallyDeleted] = useState<Set<string>>(new Set());

  const rawAssets = useMemo(() => data?.assets ?? [], [data]);

  function handleAssetDelete(id: string) {
    setLocallyDeleted((prev) => {
      const next = new Set(prev);
      next.add(id);
      return next;
    });
    setSelected((prev) => { const next = new Set(prev); next.delete(id); return next; });
    setDeleting((prev) => { const next = new Set(prev); next.delete(id); return next; });
    reload();
  }

  function handleBulkDelete() {
    const ids = confirmTargets;
    setConfirmOpen(false);
    setConfirmTarget(null);
    setConfirmTargets([]);
    ids.forEach((id) => {
      setLocallyDeleted((prev) => { const next = new Set(prev); next.add(id); return next; });
      setSelected((prev) => { const next = new Set(prev); next.delete(id); return next; });
    });
    setDeleting(new Set(ids));
    reload();
  }

  const assets = useMemo(() => rawAssets
    .filter((a) => !locallyDeleted.has(a.id))
    .filter((a) => FILTERS[filter].test(a) && `${a.name} ${a.category} ${a.brief} ${a.tags.join(" ")}`.toLowerCase().includes(query.toLowerCase())),
  [rawAssets, query, filter, locallyDeleted]);

  const counts = useMemo(() => FILTERS.map((f, i) => ({
    ...f,
    count: assets.filter((a) => FILTERS[i].test(a)).length,
  })), [assets]);

  const someSelected = selected.size > 0;
  const allSelected = assets.length > 0 && selected.size === assets.length;

  const levelCounts = useMemo(() => ({
    exported: rawAssets.filter((a) => a.latest_version?.level === "exported").length,
  }), [rawAssets]);

  const openSingleDelete = (id: string) => { setConfirmTarget(id); setConfirmTargets([id]); setConfirmOpen(true); };
  const openBulkDelete = () => { setConfirmTarget(null); setConfirmTargets([...selected]); setConfirmOpen(true); };

  return (
    <>
      <PageHeader title="Assets" description={data
        ? `${assets.length} assets · ${levelCounts.exported} exported · library: ${data.library}`
        : "The asset library"}>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-0.5 border border-input rounded-lg bg-background p-0.5">
            {VIEWS.map((v) => (
              <Button key={v.id} size="sm" onClick={() => setView(v.id)} asChild={false}
                className={cn("radius-md px-2.5 py-1.5 text-xs font-medium", view === v.id ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:bg-muted")}>
                <v.icon className="mr-1.5 size-4" /> {v.label}
              </Button>
            ))}
          </div>
          {someSelected && (
            <Button size="sm" variant="destructive" onClick={openBulkDelete} disabled={deleting.size > 0}
              className="ml-1">
              <Trash2 className="mr-2 size-4" /> Delete selected ({selected.size})
            </Button>
          )}
          <Button size="sm" asChild><Link href={url("/assets/new")}><Plus className="mr-2 size-4" /> New asset</Link></Button>
        </div>
      </PageHeader>
      <div className="grid gap-4 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative w-64">
            <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name, category, description, tags" className="pl-8" />
            {query && (
              <button type="button" onClick={() => setQuery("")}
                className="absolute right-2 top-2 size-6 text-muted-foreground hover:text-foreground" aria-label="Clear search">
                <X className="size-4" />
              </button>
            )}
          </div>
          {counts.map((f, i) => {
            const match = assets.filter((a) => FILTERS[i].test(a)).length;
            return (
              <button key={f.label} type="button" onClick={() => setFilter(i)}
                className={cn("rounded-full border px-3 py-1 text-xs transition", i === filter ? "border-primary bg-primary/15 text-primary" : "hover:border-primary/40")}>
                {f.label} <span className="text-[10px] opacity-70">{match}</span>
              </button>
            );
          })}
          {someSelected && <span className="text-xs font-medium text-muted-foreground">{selected.size} selected</span>}
        </div>
        {error && <p className="text-sm text-destructive">{error}</p>}
        {!data && <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
          <div className="flex h-full w-full flex-col items-center justify-center gap-1 text-muted-foreground animate-pulse">
            <Loader2 className="animate-spin size-6" />
            <p className="text-xs">Loading assets</p>
          </div>
        </div>}
        {data && assets.length === 0 && (
          <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
            <Box className="size-16 opacity-20 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">No assets match.</p>
            {(query || filter !== 0) && <Button variant="outline" size="sm" onClick={() => { setQuery(""); setFilter(0); }}>Clear filters</Button>}
          </div>
        )}
        {data && assets.length > 0 && view === "grid" && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
            {assets.map((a) => <AssetCard key={a.id} asset={a} selected={selected.has(a.id)} onSelect={(id, checked) => {
              setSelected((prev) => { const next = new Set(prev); if (checked) next.add(id); else next.delete(id); return next; });
            }} onDelete={(id) => handleAssetDelete(id)} deleting={deleting.has(a.id)} />)}
          </div>
        )}
        {data && assets.length > 0 && view === "table" && (
          <div className="rounded-md border">
            <Table>
              <TableHeader>
                <TableRow className="border-b">
                  <TableHead className="w-12 text-left pb-2 text-muted-foreground"><input type="checkbox" checked={allSelected} onChange={(e) => {
                    setSelected(e.target.checked ? new Set(assets.map((a) => a.id)) : new Set());
                  }} /></TableHead>
                  <TableHead className="text-left pb-2 font-medium text-muted-foreground">Name</TableHead>
                  <TableHead className="text-left pb-2 font-medium text-muted-foreground">Category · Engine</TableHead>
                  <TableHead className="text-left pb-2 font-medium text-muted-foreground">Level</TableHead>
                  <TableHead className="text-left pb-2 font-medium text-muted-foreground">Licence</TableHead>
                  <TableHead className="text-left pb-2 font-medium text-muted-foreground">Status</TableHead>
                  <TableHead className="text-right pb-2 font-medium text-muted-foreground w-20">Delete</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {assets.map((a) => {
                  const v = a.latest_version;
                  return (
                    <TableRow key={a.id} className="hover:bg-muted/50 transition-colors">
                      <TableCell className="pb-3 w-12"><input type="checkbox" checked={selected.has(a.id)} onChange={(e) => {
                        setSelected((prev) => { const next = new Set(prev); if (e.target.checked) next.add(a.id); else next.delete(a.id); return next; });
                      }} /></TableCell>
                      <TableCell className="pb-3"><Link href={url(`/assets/${a.id}`)} className="font-medium">{a.name}</Link></TableCell>
                      <TableCell className="pb-3 text-muted-foreground">{a.category} · {a.engine}</TableCell>
                      <TableCell className="pb-3">
                        <Badge variant="outline" className={cn("text-xs", v?.level === "exported" ? "text-primary" : "text-muted-foreground")}>
                          {v?.level ?? "draft"}
                        </Badge>
                      </TableCell>
                      <TableCell className="pb-3 text-muted-foreground">{v?.licence ?? "unknown"}</TableCell>
                      <TableCell className="pb-3">
                        <RunStatusInline status={v?.status ?? "planned"} interrupted={v?.interrupted} />
                      </TableCell>
                      <TableCell className="pb-3 text-right">
                        <button type="button" onClick={(e) => { e.stopPropagation(); openSingleDelete(a.id); }}
                          disabled={deleting.has(a.id)} className="text-xs text-destructive underline underline-offset-4 hover:bg-destructive/10 rounded px-1 py-0.5">
                          Delete
                        </button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
        )}
        <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>{confirmTargets.length > 1 ? `Delete ${confirmTargets.length} assets?` : `Delete "${confirmTarget}"?`}</DialogTitle>
              <DialogDescription>{confirmTargets.length > 1
                ? "This cannot be undone and will remove all versions of each selected asset."
                : `This cannot be undone and will remove all versions of "${confirmTarget}".`}</DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button variant="outline" size="sm" onClick={() => { setConfirmTarget(null); setConfirmTargets([]); }} disabled={deleting.size > 0}>
                Cancel
              </Button>
              <Button variant="destructive" size="sm" onClick={() => {
                setConfirmTarget(null);
                setConfirmTargets([]);
                if (confirmTargets.length > 1) handleBulkDelete();
                else if (confirmTarget) handleAssetDelete(confirmTarget);
              }} disabled={deleting.size > 0}>
                {deleting.size > 0 ? <span className="flex items-center gap-1">Deleting...</span> : "Delete"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </>
  );
}

function RunStatusInline({ status, interrupted }: { status: string; interrupted?: boolean }) {
  const map: Record<string, { label: string; cls: string }> = {
    planned: { label: "Planned", cls: "bg-muted text-muted-foreground" },
    running: { label: "Running", cls: "bg-primary/15 text-primary border-primary/30" },
    completed: { label: "Completed", cls: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30" },
    failed: { label: "Failed", cls: "bg-destructive/15 text-red-300 border-destructive/40" },
    cancelled: { label: "Cancelled", cls: "bg-muted text-muted-foreground" },
    interrupted: { label: "Interrupted", cls: "bg-amber-500/10 text-amber-300 border-amber-500/30" },
  };
  const m = map[status] ?? map.planned;
  return (
    <Badge variant="outline" className={cn("text-xs gap-1.5 capitalize", m.cls)}>
      {status === "running" && <span className="size-1.5 animate-pulse rounded-full bg-primary" />}
      {interrupted && <span className="size-1.5 rounded-full bg-amber-400" />}
      {m.label}
    </Badge>
  );
}

