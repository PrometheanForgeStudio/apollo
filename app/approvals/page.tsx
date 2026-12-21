"use client";

import { useEffect, useState } from "react";
import { Inbox } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApprovalRow } from "@/components/studio/approvals";
import type { Approval, AssetSummary } from "@/lib/studio-types";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";

type PendingApproval = Approval & { asset: string; asset_name?: string; version: string };

export default function ApprovalsPage() {
  const url = useProjectUrl();
  const { data: pending } = usePoll<{ pending: PendingApproval[] }>(url("/api/approvals"), 4000);
  const [refreshing, setRefreshing] = useState(false);

  // One asset summary per asset that has a pending gate, so we can link to it.
  const [assets, setAssets] = useState<Record<string, AssetSummary>>({});

  useEffect(() => {
    let mounted = true;
    (async () => {
      const all = await fetch(url("/api/assets")).then((r) => (r.ok ? r.json() : { assets: [] })).then((d) => d.assets ?? []);
      if (mounted) setAssets(Object.fromEntries(all.map((a: AssetSummary) => [a.id, a])));
    })();
    return () => { mounted = false; };
  }, [url]);

  async function refresh() {
    setRefreshing(true);
    try {
      await fetch(url("/api/approvals"), { method: "GET" });
    } finally {
      setRefreshing(false);
    }
  }

  const gates = pending?.pending ?? [];

  return (
    <>
      <PageHeader title="Approvals" description={gates.length === 0
        ? "Nothing is waiting on you. Every pipeline stage has run to completion."
        : `A pipeline stage is waiting for your decision before the asset can move on.`}>
        <Button onClick={refresh} disabled={refreshing} size="sm">
          {refreshing ? (
            <span className="flex items-center gap-1">
              <span className="size-3.5 animate-spin" /> Refreshing…
            </span>
          ) : (
            <>
              <Inbox className="size-3.5 mr-1.5" /> Refresh
            </>
          )}
        </Button>
      </PageHeader>
      {gates.length === 0 && (
        <Card className="mt-4">
          <CardContent className="p-8 text-center text-muted-foreground">
            <Inbox className="mx-auto mb-2 size-10 opacity-40" />
            <p>No pending approvals</p>
          </CardContent>
        </Card>
      )}
      {gates.length > 0 && (
        <div className="mt-4 grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Waiting on your decision</CardTitle>
              <CardDescription>
                Each gate shows the stage, which tool runs it, and whether this machine can run it. Approve to let the
                pipeline continue; reject to stop the version at that stage.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2">
              {gates.map((g) => {
                return (
                  <Card key={`${g.asset}-${g.version}-${g.stage_id}`} className="border-l-2 border-amber-500 pl-3">
                    <CardHeader className="flex flex-row items-center justify-between gap-2 pb-1">
                      <div className="min-w-0 flex items-center gap-2">
                        <span className="font-medium truncate">{g.asset_name ?? g.asset}</span>
                        <span className="text-xs text-muted-foreground">{g.version}</span>
                      </div>
                      <span className="text-xs text-muted-foreground">{g.when}</span>
                    </CardHeader>
                    <CardContent className="pt-1">
                      <ApprovalRow approval={g} assetId={g.asset} version={g.version} />
                    </CardContent>
                  </Card>
                );
              })}
            </CardContent>
          </Card>
          <div className="grid gap-4">
            {gates.map((g) => {
              const asset = assets[g.asset];
              return (
                <Card key={`detail-${g.asset}-${g.version}-${g.stage_id}`}>
                  <CardHeader>
                    <CardTitle className="text-sm">{asset?.name ?? g.asset}</CardTitle>
                    <CardDescription>{g.stage_id} · {g.when} · {asset?.category ?? ""} · {asset?.engine}</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ApprovalRow approval={g} assetId={g.asset} version={g.version} />
                    {asset && (
                      <p className="mt-2 text-xs text-muted-foreground">
                        Open the <a href={url(`/assets/${g.asset}?v=${g.version}`)} className="underline-offset-2 hover:underline">asset page</a>
                        to review its inputs and outputs before you decide.
                      </p>
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      )}
    </>
  );
}
