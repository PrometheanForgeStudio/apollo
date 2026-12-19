"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CommandForm } from "@/components/command-form";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { usePoll } from "@/hooks/use-poll";
import type { CliCommand, FormValues } from "@/lib/types";

function leaves(node: CliCommand): CliCommand[] {
  return node.commands.length ? node.commands.flatMap(leaves) : [node];
}

function ToolsBrowser() {
  const router = useRouter();
  const params = useSearchParams();
  const [filter, setFilter] = useState("");
  const project = params.get("project") ?? "";
  const proj = project ? `&project=${project}` : "";
  const { data: tree, error } = usePoll<CliCommand>(`/api/cli${proj ? `?project=${project}` : ""}`, 0);
  const selected = params.get("cmd")?.split(".") ?? null;
  const prefill = useMemo(() => {
    const raw = params.get("prefill");
    try {
      return raw ? (JSON.parse(raw) as FormValues) : undefined;
    } catch {
      return undefined;
    }
  }, [params]);

  const command = useMemo(() => {
    if (!selected || !tree) return null;
    let node: CliCommand | undefined = tree;
    for (const name of selected) {
      node = node.commands.find((c) => c.name === name);
      if (!node) return null;
    }
    return node.commands.length === 0 ? node : null;
  }, [tree, selected]);
  const domain = tree?.commands.find((d) => d.name === selected?.[0]);

  const q = filter.trim().toLowerCase();
  const domains = (tree?.commands ?? [])
    .map((d) => ({ d, items: leaves(d).filter((c) => !q || c.path.join(" ").includes(q) || (c.help ?? "").toLowerCase().includes(q)) }))
    .filter((x) => x.items.length);

  return (
    <div className="grid min-h-0 flex-1 md:grid-cols-[280px_1fr]">
      <ScrollArea className="h-full border-r">
        <div className="p-4 space-y-4">
          <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Tools</h2>
          <Input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Search tools" className="w-full" />
          {domains.map((x) => (
            <Card key={x.d.name} className="hover:border-primary/50 transition cursor-pointer group" onClick={() => router.push(`/tools?cmd=${x.d.path.join(".")}${proj}`)}>
              <CardHeader className="flex flex-row items-center justify-between py-2">
                <CardTitle className="text-sm truncate">{x.d.name}</CardTitle>
                <Badge className="text-xs">{x.items.length}</Badge>
              </CardHeader>
              <CardContent className="py-2">
                <p className="text-xs text-muted-foreground line-clamp-2">{x.d.help ?? ""}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </ScrollArea>
      <div className="h-full overflow-y-auto p-4">
        {error && <div className="p-4 rounded-lg border border-destructive/50 bg-destructive/5 text-sm text-destructive">{error}</div>}
        {command ? (
          <div className="max-w-2xl">
            <PageHeader title={command.name} description={command.help ?? ""}>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/tools?cmd=${command.path.join(".")}${proj}&prefill=${encodeURIComponent(JSON.stringify(prefill ?? {}))}`}>
                  Reset
                </Link>
              </Button>
            </PageHeader>
            <CommandForm command={command} prefill={prefill ?? {}} />
          </div>
        ) : (
          <div className="p-8 text-center text-muted-foreground">Select a tool to run it.</div>
        )}
      </div>
    </div>
  );
}

export default function ToolsPage() {
  return (
    <div className="flex min-h-svh flex-col">
      <PageHeader title="All tools" description="Every `python -m tools` command, drawn from the CLI itself. Run one as a job and watch it live." />
      <Suspense>
        <ToolsBrowser />
      </Suspense>
    </div>
  );
}
