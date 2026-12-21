"use client";

import { ArrowRight, Bot, Boxes, Plus, Wrench } from "lucide-react";
import Link from "next/link";
import { elapsed } from "@/components/job-view";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { AssetCard } from "@/components/studio/asset-card";
import { FitBadge } from "@/components/studio/badges";
import { HardwareSummary } from "@/components/studio/panels";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import type { AssetSummary, Hardware, Provider } from "@/lib/studio-types";
import type { Job } from "@/lib/types";

export default function StudioHome() {
  const url = useProjectUrl();
  const { data: assets, reload } = usePoll<{ library: string; assets: AssetSummary[] }>(url("/api/assets"), 8000);
  const { data: registry } = usePoll<{ hardware: Hardware; providers: Provider[] }>(url("/api/studio/providers"), 60000);
  const { data: jobs } = usePoll<Job[]>(url("/api/jobs?limit=8"), 4000);
  const providers = registry?.providers ?? [];
  const ready = providers.filter((p) => p.assessment.level === "suitable" || p.assessment.level === "reduced");
  const capabilities = new Set(ready.flatMap((p) => p.capabilities.map((c) => c.id)));

  return (
    <>
      <PageHeader title="Studio" description="Make game assets with the tools this machine can run, and know what state each one is in">
        <Button size="sm" variant="outline" asChild><Link href={url("/agents")}><Bot /> Ask an agent</Link></Button>
        <Button size="sm" asChild><Link href={url("/assets/new")}><Plus /> New asset</Link></Button>
      </PageHeader>
      <div className="grid gap-4 p-4">
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="text-sm">Recent assets</CardTitle>
              <CardAction><Button size="sm" variant="ghost" asChild><Link href={url("/assets")}>Library <ArrowRight /></Link></Button></CardAction>
            </CardHeader>
            <CardContent>
              {assets?.assets.length === 0 && (
                <div className="flex flex-col items-start gap-3 rounded-lg border border-dashed p-6 text-sm text-muted-foreground">
                  <Boxes className="size-6" />
                  No assets yet. Start with a 3D prop: a Blender recipe, a KILN model, a picture through Pixal3D, or a GLB you already have.
                  <Button size="sm" asChild><Link href={url("/assets/new")}><Plus /> New asset</Link></Button>
                </div>
              )}
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {assets?.assets.slice(0, 6).map((a) => (
                  <AssetCard key={a.id} asset={a} onDelete={() => reload()} />
                ))}
              </div>
            </CardContent>
          </Card>
          <div className="grid content-start gap-4">
            <Card>
              <CardHeader><CardTitle className="text-sm">This machine</CardTitle></CardHeader>
              <CardContent>{registry ? <HardwareSummary hw={registry.hardware} /> : <p className="text-sm text-muted-foreground">Checking…</p>}</CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Providers</CardTitle>
                <CardAction><Button size="sm" variant="ghost" asChild><Link href={url("/providers")}>All <ArrowRight /></Link></Button></CardAction>
              </CardHeader>
              <CardContent className="grid gap-1.5 text-sm">
                {registry && <p className="text-xs text-muted-foreground">{ready.length} of {providers.length} run here · {capabilities.size} capabilities available</p>}
                {providers.map((p) => (
                  <Link key={p.id} href={url(`/providers#${p.id}`)} className="flex items-center gap-2 rounded-md px-1 py-0.5 hover:bg-accent">
                    <span className="flex-1 truncate">{p.name}</span>
                    <FitBadge level={p.assessment.level} />
                  </Link>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Latest jobs</CardTitle>
            <CardAction><Button size="sm" variant="ghost" asChild><Link href={url("/jobs")}>All jobs <ArrowRight /></Link></Button></CardAction>
          </CardHeader>
          <CardContent className="grid gap-1">
            {jobs?.length === 0 && <p className="text-sm text-muted-foreground">Nothing has run yet.</p>}
            {jobs?.map((j) => (
              <Link key={j.id} href={url(j.kind === "agent" && j.threadId ? `/agents/${j.threadId}` : `/jobs/${j.id}`)} className="flex items-center gap-3 rounded-md px-2 py-1.5 hover:bg-accent">
                {j.kind === "agent" ? <Bot className="size-4 shrink-0 text-muted-foreground" /> : <Wrench className="size-4 shrink-0 text-muted-foreground" />}
                <span className="min-w-0 flex-1 truncate font-mono text-xs">{j.title}</span>
                <span className="text-xs text-muted-foreground">{elapsed(j)}</span>
                <StatusBadge status={j.status} />
              </Link>
            ))}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
