"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { AgentComposer } from "@/components/agent-composer";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import { runner } from "@/lib/runners";
import type { Thread } from "@/lib/types";

function relativeTime(iso: string): string {
  const s = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 1000));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 172800) return "yesterday";
  return `${Math.floor(s / 86400)}d ago`;
}

export default function AgentsPage() {
  const router = useRouter();
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const url = useProjectUrl();
  const proj = project ? `?project=${project}` : "";
  const { data: threads } = usePoll<(Thread & { running: boolean; waiting: number })[]>(url(`/api/threads${proj}`), 4000);
  const [query, setQuery] = useState("");
  const [deleting, setDeleting] = useState<string | null>(null);
  const [composerOpen, setComposerOpen] = useState(true);

  async function doDelete(id: string) {
    const res = await fetch(url(`/api/threads/${id}/delete${proj}`), { method: "DELETE" });
    if (!res.ok) throw new Error((await res.json()).error);
    setDeleting(null);
  }

  const list = threads ?? [];
  const filtered = list.filter(
    (t) =>
      !query ||
      t.title.toLowerCase().includes(query.toLowerCase()) ||
      t.turns.some((turn) => turn.prompt.toLowerCase().includes(query.toLowerCase())) ||
      t.events?.some((e) => e.text.toLowerCase().includes(query.toLowerCase()))
  );

  return (
    <>
      <PageHeader
        title="Agents"
        description={`${list.length} conversation${list.length === 1 ? "" : "s"} with the agent programs. Each keeps its session, so the agent remembers it`}
      >
        <button
          type="button"
          onClick={() => setComposerOpen((o) => !o)}
          className="rounded-lg border px-2.5 py-1.5 text-xs font-medium transition"
        >
          {composerOpen ? "Collapse" : "Compose"}
        </button>
      </PageHeader>
      {composerOpen && (
        <div className="px-4 pb-2">
          <AgentComposer className="mb-4" />
        </div>
      )}
      <div className="p-4 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search conversations" className="w-80" />
          <Button onClick={() => setQuery("")}>Clear</Button>
        </div>
        <div className="grid gap-2">
          {filtered.map((t) => {
            const r = runner(t.runner);
            return (
              <Card
                key={t.id}
                className="hover:border-primary/50 transition cursor-pointer group"
                onClick={() => router.push(`/agents/${t.id}${proj}`)}
              >
                <CardHeader className="flex flex-row items-center justify-between py-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <CardTitle className="text-sm truncate">{t.title}</CardTitle>
                    <span className="flex items-center gap-1 text-[10px]">
                      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: "var(--muted-foreground)" }} />
                      {r.name}
                    </span>
                  </div>
                  <Badge variant={t.running ? "default" : "secondary"}>
                    {t.running ? "running" : t.waiting ? `waiting (${t.waiting})` : "idle"}
                  </Badge>
                </CardHeader>
                <CardContent className="py-2">
                  <p className="text-xs text-muted-foreground line-clamp-2">{t.turns.map((turn) => turn.prompt).join(" → ")}</p>
                  <div className="flex items-center gap-3 mt-1">
                    <span className="text-xs font-medium">{t.turns.length} turn{t.turns.length === 1 ? "" : "s"}</span>
                    <span className="text-xs text-muted-foreground">started {relativeTime(t.createdAt)}</span>
                  </div>
                </CardContent>
              </Card>
            );
          })}
          {filtered.length === 0 && <p className="text-sm text-muted-foreground">No conversations yet.</p>}
        </div>
      </div>
      {deleting && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm">
          <div className="bg-card p-4 rounded-lg shadow-lg w-96">
            <h3 className="text-sm font-medium mb-3">Delete conversation?</h3>
            <p className="text-sm text-muted-foreground mb-4">This cannot be undone.</p>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setDeleting(null)}>
                Cancel
              </Button>
              <Button variant="destructive" onClick={async () => {
                await doDelete(deleting!);
              }}>
                Delete
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
