"use client";

import { Box, Loader2, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { LevelBadge, LicenceBadge, RunStatus } from "@/components/studio/badges";
import { useProjectUrl } from "@/hooks/use-project-url";
import { formatBytes } from "@/lib/files";
import { libraryUrl, type AssetSummary } from "@/lib/studio-types";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { CardAction, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export function AssetCard({
  asset,
  onDelete,
  onSelect,
  selected = false,
  deleting = false,
  loading = false,
}: {
  asset: AssetSummary;
  /** Signalled by the card after its own confirmation dialog; parent may use it to remove the card from its list. */
  onDelete?: (id: string) => void;
  onSelect?: (id: string, checked: boolean) => void;
  selected?: boolean;
  deleting?: boolean;
  loading?: boolean;
}) {
  const url = useProjectUrl();
  const router = useRouter();
  const v = asset.latest_version;
  const [localDeleting, setLocalDeleting] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const handleCardClick = () => router.push(url(`/assets/${asset.id}`));

  async function deleteAsset() {
    setLocalDeleting(true);
    try {
      const res = await fetch(`/api/assets/${asset.id}/delete`, { method: "DELETE" });
      const body = await res.json();
      if (!res.ok) {
        toast.error(body.error ?? `Could not delete ${asset.name}`);
        return;
      }
      toast.success(`Deleted ${asset.name}`);
      onDelete?.(asset.id);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setLocalDeleting(false);
      setConfirmOpen(false);
    }
  }

  const main = v?.main_artifact;
  const glb = main && main.kind === "mesh.glb" ? url(libraryUrl(asset.id, v!.version, main.path)) : null;
  const thumb = v?.thumbnail?.kind === "image.png" ? url(libraryUrl(asset.id, v!.version, v!.thumbnail.path)) : null;

  // Status shown as an overlay on the thumbnail: only meaningful states get a chip.
  const statusChip = v && v.status !== "completed" && v.status !== "planned"
    ? <Badge variant="outline" className="absolute left-2 top-2 z-20 text-xs font-medium shadow-sm"
        data-status={v.status}>
        {v.interrupted ? <RunStatus status="interrupted" className="mr-1" /> : null}
        {v.status}
      </Badge>
    : null;

  return (
    <div onClick={handleCardClick} className={cn("group block overflow-hidden rounded-lg border bg-card cursor-pointer transition hover:border-primary/50", selected ? "ring-2 ring-primary" : "border-border")}>
      {loading && <div className="absolute inset-0 bg-background/60 z-10" />}
      <div className="flex items-center justify-between p-2">
        <div className="flex items-center gap-2">
          {onSelect && (
            <input type="checkbox" checked={selected} onChange={(e) => onSelect(asset.id, e.target.checked)} onClick={(e) => e.stopPropagation()}
              className="size-4 opacity-0 group-hover:opacity-100 transition" aria-label={`Select ${asset.name}`} />
          )}
        </div>
        <button type="button" onClick={(e) => { e.stopPropagation(); setConfirmOpen(true); }} disabled={deleting || localDeleting}
          className="size-6 opacity-0 group-hover:opacity-100 transition hover:bg-destructive/10"
          title="Delete asset">
          {localDeleting ? <Loader2 className="animate-spin size-4" /> : <Trash2 size={16} strokeWidth={2} />}
        </button>
      </div>
      <CardHeader className="aspect-[4/3] bg-muted/30 p-0">
        {loading ? (
          <div className="pointer-events-none flex h-full flex-col items-center justify-center gap-1 text-muted-foreground">
            <Loader2 className="animate-spin size-8" />
          </div>
        ) : thumb ? (
          <div className="relative h-full w-full">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={thumb} alt={asset.name} className="h-full w-full object-cover" />
            {statusChip}
          </div>
        ) : (
          <div className="pointer-events-none flex h-full flex-col items-center justify-center gap-1 text-muted-foreground">
            <Box className="size-8" />
            {glb && main && <span className="text-xs">GLB · {formatBytes(main.bytes)}</span>}
          </div>
        )}
      </CardHeader>
      <CardContent className="grid gap-1.5 p-3">
        <div className="flex items-center gap-2">
          <span className="min-w-0 flex-1 truncate text-sm font-medium">{asset.name}</span>
          {statusChip && <RunStatus status={v!.interrupted ? "interrupted" : v!.status} className="ml-1" />}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <LevelBadge level={v?.level ?? "draft"} />
          {v && <LicenceBadge classification={v.licence} />}
          <span className="text-xs text-muted-foreground">{asset.category} · {asset.engine}{v ? ` · ${v.version}` : ""}</span>
        </div>
      </CardContent>
      {main && glb && (
        <CardAction className="pt-2">
          <button type="button" onClick={(e) => { e.stopPropagation(); window.open(glb, "_blank"); }}
            className="flex items-center justify-center gap-1 rounded-md border border-input bg-muted px-2 py-1 text-xs text-muted-foreground hover:bg-muted/80"
            title="Open GLB">
            <span className="size-3.5">↗</span> Open GLB
          </button>
        </CardAction>
      )}
      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete &quot;{asset.name}&quot;?</DialogTitle>
            <DialogDescription>This cannot be undone and will remove all versions of this asset.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" size="sm" onClick={(e) => { e.stopPropagation(); setConfirmOpen(false); }} disabled={deleting || localDeleting}>
              Cancel
            </Button>
            <Button variant="destructive" size="sm" onClick={(e) => { e.stopPropagation(); deleteAsset(); }} disabled={deleting || localDeleting}>
              {localDeleting ? <Loader2 className="animate-spin size-3" /> : "Delete"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
