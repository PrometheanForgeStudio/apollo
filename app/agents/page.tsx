"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, Suspense } from "react";
import { Search } from "lucide-react";
import { toast } from "sonner";
import { AgentComposer } from "@/components/agent-composer";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { usePoll } from "@/hooks/use-poll";
import type { Thread } from "@/lib/types";

export default function AgentsPage() {
  const router = useRouter();
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  const { data: threads } = usePoll<(Thread & { running: boolean; waiting: number })[]>(`/api/threads${proj}`, 4000);
  const [query, setQuery] = useState("");
  const [renaming, setRenaming] = useState<{ id: string; title: string } | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);

  async function doRename(id: string, title: string) {
    const res = await fetch(`/api/threads/${id}/rename${proj}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title }) });
    if (!res.ok) throw new Error((await res.json()).error);
    toast.success("Renamed");
    setRenaming(null);
  }

  async function doDelete(id: string) {
    const res = await fetch(`/api/threads/${id}/delete${proj}`, { method: "DELETE" });
    if (!res.ok) throw new Error((await res.json()).error);
    setDeleting(null);
  }

  const filtered = threads?.filter(
    (t) =>
      !query ||
      t.title.toLowerCase().includes(query.toLowerCase()) ||
      t.turns.some((turn) => turn.prompt.toLowerCase().includes(query.toLowerCase())) ||
      t.events?.some((e) => e.text.toLowerCase().includes(query.toLowerCase()))
  );

  return (
    <>
      <PageHeader title="Agents" description="Conversations with the agent programs. Each keeps its session, so the agent remembers it">
        <AgentComposer />
      </PageHeader>
      <div className="p-4 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search conversations" className="w-80" />
          <Button onClick={() => setQuery("")}>Clear</Button>
        </div>
        <div className="grid gap-2">
          {filtered?.map((t) => (
            <Card key={t.id} className="hover:border-primary/50 transition cursor-pointer group" onClick={() => router.push(`/agents/${t.id}${proj}`)}>
              <CardHeader className="flex flex-row items-center justify-between py-2">
                <CardTitle className="text-sm truncate">{t.title}</CardTitle>
                <Badge variant={t.running ? "default" : "secondary"}>{t.running ? "running" : t.waiting ? `waiting (${t.waiting})` : "idle"}</Badge>
              </CardHeader>
              <CardContent className="py-2">
                <p className="text-xs text-muted-foreground line-clamp-2">{t.turns.map((turn) => turn.prompt).join(" → ")}</p>
              </CardContent>
            </Card>
          ))}
          {filtered?.length === 0 && <p className="text-sm text-muted-foreground">No conversations yet.</p>}
        </div>
      </div>
    </>
  );
}
