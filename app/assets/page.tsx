"use client";

import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { PageHeader } from "@/components/page-header";
import { AssetCard } from "@/components/studio/asset-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import type { AssetSummary, Level } from "@/lib/studio-types";
import { cn } from "@/lib/utils";

const FILTERS: { label: string; test: (a: AssetSummary) => boolean }[] = [
  { label: "All", test: () => true },
  { label: "Exported", test: (a) => a.latest_version?.level === "exported" },
  { label: "Needs work", test: (a) => !!a.latest_version && ["failed", "cancelled"].includes(a.latest_version.status) },
  { label: "Running", test: (a) => a.latest_version?.status === "running" },
  { label: "Rights unknown", test: (a) => a.latest_version?.licence === "unknown" },
];

export default function AssetsPage() {
  const url = useProjectUrl();
  const { data, error } = usePoll<{ library: string; assets: AssetSummary[] }>(url("/api/assets"), 6000);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState(0);
  const assets = (data?.assets ?? []).filter((a) => FILTERS[filter].test(a) && `${a.name} ${a.category} ${a.tags.join(" ")}`.toLowerCase().includes(query.toLowerCase()));
  const counts = (level: Level) => (data?.assets ?? []).filter((a) => (a.latest_version?.level ?? "draft") === level).length;

  return (
    <>
      <PageHeader title="Assets" description={data ? `${data.assets.length} assets · ${counts("exported")} exported · library: ${data.library}` : "The asset library"}>
        <Button size="sm" asChild><Link href={url("/assets/new")}><Plus /> New asset</Link></Button>
      </PageHeader>
      <div className="grid gap-4 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative w-64">
            <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search" className="pl-8" />
          </div>
          {FILTERS.map((f, i) => (
            <button key={f.label} type="button" onClick={() => setFilter(i)}
              className={cn("rounded-full border px-3 py-1 text-xs transition", i === filter ? "border-primary bg-primary/15 text-primary" : "hover:border-primary/40")}>
              {f.label}
            </button>
          ))}
        </div>
        {error && <p className="text-sm text-red-300">{error}</p>}
        {data && assets.length === 0 && <p className="text-sm text-muted-foreground">No assets match.</p>}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {assets.map((a) => <AssetCard key={a.id} asset={a} />)}
        </div>
      </div>
    </>
  );
}
