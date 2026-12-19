"use client";

import { ExternalLink, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { IntegrationCard } from "@/components/integration-card";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import type { Integration } from "@/lib/server/integrations";

function Connected() {
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  const openId = params.get("open");
  const [refresh, setRefresh] = useState(0);
  const { data: tools } = usePoll<Integration[]>(`/api/integrations${proj}${refresh ? `&refresh=${refresh}` : ""}`, 15000);
  const embedded = tools?.find((t) => t.id === openId && t.url);

  if (embedded)
    return (
      <div className="flex h-svh flex-col">
        <PageHeader title={embedded.name} description={embedded.role}>
          <Button size="sm" variant="ghost" asChild><Link href={`/connected${proj}`}>All tools</Link></Button>
          <Button size="sm" variant="outline" asChild>
            <a href={embedded.url} target="_blank" rel="noreferrer"><ExternalLink /> New tab</a>
          </Button>
        </PageHeader>
        <iframe src={embedded.url} title={embedded.name} className="w-full flex-1 border-0 bg-background" />
      </div>
    );

  const agents = tools?.filter((t) => t.id.startsWith("agent-")) ?? [];
  const others = tools?.filter((t) => !t.id.startsWith("agent-")) ?? [];
  return (
    <>
      <PageHeader title="Connected tools" description="The studios, engines and agents the pipelines use, and whether they are up">
        <Button size="sm" variant="outline" onClick={() => setRefresh(Date.now())}><RefreshCw /> Check again</Button>
      </PageHeader>
      <div className="grid gap-6 p-4">
        <section className="grid gap-3">
          <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Studios and engines</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{others.map((t) => <IntegrationCard key={t.id} tool={t} />)}</div>
        </section>
        <section className="grid gap-3">
          <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Agents</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">{agents.map((t) => <IntegrationCard key={t.id} tool={t} />)}</div>
        </section>
      </div>
    </>
  );
}

export default function ConnectedPage() {
  return (
    <Suspense>
      <Connected />
    </Suspense>
  );
}
