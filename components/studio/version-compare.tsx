"use client";

import { useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ModelView } from "@/components/studio/model-view";
import { libraryUrl, type VersionRecord } from "@/lib/studio-types";
import { formatBytes } from "@/lib/files";
import { useProjectUrl } from "@/hooks/use-project-url";

/** Side-by-side view of two versions of the same asset: processed GLB, size, validation result. */
export function VersionCompare({
  assetId,
  versions,
}: {
  assetId: string;
  versions: VersionRecord[];
}) {
  const url = useProjectUrl();
  const lib = (version: string, rel: string) => url(libraryUrl(assetId, version, rel));

  const withGlb = versions.filter(
    (v) => v.main_artifact && v.artifacts[v.main_artifact]?.kind === "mesh.glb",
  );

  const [leftVersion, setLeftVersion] = useState<string | null>(
    withGlb[0]?.version ?? null,
  );
  const [rightVersion, setRightVersion] = useState<string | null>(
    withGlb[1]?.version ?? withGlb[0]?.version ?? null,
  );

  const pick = (versions: VersionRecord[], value: string | null) =>
    versions.find((v) => v.version === value) ?? null;
  const L = pick(withGlb, leftVersion);
  const R = pick(withGlb, rightVersion);

  const glbOf = (v: VersionRecord | null) =>
    v && v.main_artifact ? (v.artifacts[v.main_artifact] ?? null) : null;

  const leftGlb = glbOf(L);
  const rightGlb = glbOf(R);

  if (withGlb.length === 0) {
    return (
      <Card>
        <CardHeader><CardTitle className="text-sm">Compare versions</CardTitle></CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">No processed versions to compare yet.</p>
        </CardContent>
      </Card>
    );
  }

  if (!L || !R) {
    return (
      <Card>
        <CardHeader><CardTitle className="text-sm">Compare versions</CardTitle></CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">Pick two versions to compare.</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Compare versions</CardTitle>
        <CardDescription>Side by side: pick any two processed versions of this asset.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 pt-2">
        <div className="flex items-end gap-2">
          <Select
            value={leftVersion ?? ""}
            onValueChange={(v) => setLeftVersion(v || null)}
          >
            <SelectTrigger className="w-48">
              <SelectValue placeholder={L.version} />
            </SelectTrigger>
            <SelectContent>
              {withGlb.map((v) => (
                <SelectItem key={v.version} value={v.version}>
                  {v.version}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <span className="text-xs text-muted-foreground">against</span>
          <Select
            value={rightVersion ?? ""}
            onValueChange={(v) => setRightVersion(v || null)}
          >
            <SelectTrigger className="w-48">
              <SelectValue placeholder={R.version} />
            </SelectTrigger>
            <SelectContent>
              {withGlb.map((v) => (
                <SelectItem key={v.version} value={v.version}>
                  {v.version}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <VersionPanel version={L.version} glb={leftGlb} url={lib} />
          <VersionPanel version={R.version} glb={rightGlb} url={lib} />
        </div>

        {leftGlb && rightGlb && (
          <div className="grid gap-2 text-xs text-muted-foreground border-t border-border/50 pt-3">
            <div className="grid gap-1 md:grid-cols-3">
              <div>
                <span className="font-mono">{leftGlb.bytes} bytes</span>
                <span className="ml-2">L size</span>
              </div>
              <div>
                <span className="font-mono">{rightGlb.bytes} bytes</span>
                <span className="ml-2">R size</span>
              </div>
              <div className="font-mono">
                {leftGlb.bytes === rightGlb.bytes ? "identical size" : Math.abs(leftGlb.bytes - rightGlb.bytes).toLocaleString() + " B difference"}
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function VersionPanel({
  version,
  glb,
  url,
}: {
  version: string;
  glb: { path: string; bytes: number; stage: string; provider: string; provider_version: string | null; created_at: string } | null;
  url: (version: string, rel: string) => string;
}) {
  const glbUrl = glb ? url(version, glb.path) : null;
  return (
    <Card className="h-full border border-border/50">
      <CardHeader className="pb-1">
        <CardTitle className="text-xs font-medium">{version}</CardTitle>
        <CardDescription className="text-xs text-muted-foreground">
          {glb ? `${glb.stage} · ${glb.provider}${glb.provider_version ? ` · ${glb.provider_version}` : ""}` : "No processed GLB"}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2 h-[340px] min-h-[340px]">
        {glbUrl ? (
          <div className="relative checker aspect-square overflow-hidden rounded-md border border-border/50">
            <ModelView src={glbUrl} className="size-full" />
          </div>
        ) : (
          <div className="checker aspect-square flex items-center justify-center text-muted-foreground text-xs">
            No model to preview
          </div>
        )}
        <div className="grid gap-1 text-xs">
          <div className="font-mono">{formatBytes(glb?.bytes ?? 0)}</div>
          <div className="text-muted-foreground">{glb?.created_at.slice(0, 16) ?? "—"}</div>
        </div>
      </CardContent>
    </Card>
  );
}
