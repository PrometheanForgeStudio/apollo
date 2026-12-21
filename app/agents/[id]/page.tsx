"use client";

import { Send, Download, Edit2, Trash2, GitBranch } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { AgentTurn } from "@/components/agent-transcript";
import { StopButton } from "@/components/job-view";
import { PageHeader } from "@/components/page-header";
import { AgentJobs, EventCard } from "@/components/thread-events";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { usePoll } from "@/hooks/use-poll";
import { ROLES } from "@/lib/roles";
import { runner, RUNNERS } from "@/lib/runners";
import type { Job, Thread } from "@/lib/types";

function relativeTime(iso: string): string {
  const s = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 1000));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 172800) return "yesterday";
  return `${Math.floor(s / 86400)}d ago`;
}

export default function ThreadPage() {
  const router = useRouter();
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  const { id } = useParams<{ id: string }>();
  // Reloaded when the Studio pushes a change: new questions, answers, turns.
  const { data, reload } = usePoll<{ thread: Thread; jobs: (Job | null)[] }>(`/api/threads/${id}${proj}`, 5000);
  const { data: started } = usePoll<Job[]>(`/api/jobs?kind=tool&thread=${id}&limit=30${proj}`, 5000);
  const [lastJob, setLastJob] = useState<Job | null>(null);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [renameTitle, setRenameTitle] = useState("");
  const [branching, setBranching] = useState<{ turnIndex: number; prompt: string; runner: string; role: string } | null>(null);
  const [deleting, setDeleting] = useState<boolean | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const thread = data?.thread;
  const lastId = thread?.turns.at(-1)?.jobId;
  const working = !lastJob || lastJob.id !== lastId ? data?.jobs.at(-1)?.status === "running" : lastJob.status === "running";

  const onStatus = useCallback((job: Job) => setLastJob((prev) => (prev?.status === job.status && prev.id === job.id ? prev : job)), []);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [thread?.turns.length, thread?.events?.length]);

  async function send() {
    if (!prompt.trim() || busy) return;
    const text = prompt.trim();
    setPrompt("");
    setBusy(true);
    try {
      const res = await fetch(`/api/threads/${id}${proj}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: text }),
      });
      if (!res.ok) throw new Error((await res.json()).error ?? "Could not send");
      await reload();
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function doRename() {
    if (!renameTitle.trim()) return;
    setRenaming(false);
    try {
      const res = await fetch(`/api/threads/${id}/rename${proj}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: renameTitle.trim() }),
      });
      if (!res.ok) throw new Error((await res.json()).error);
      await reload();
    } catch (error) {
      toast.error((error as Error).message);
    }
  }

  async function exportThread(format: "json" | "markdown") {
    const res = await fetch(`/api/threads/${id}/export${proj}?format=${format}`);
    if (!res.ok) return toast.error("Could not export");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${thread?.title ?? "conversation"}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (!thread) return <PageHeader title="Conversation" />;
  const r = runner(thread.runner);
  return (
    <div className="flex h-svh flex-col">
      <PageHeader
        title={thread.title}
        description={`${r.name} · ${thread.role} · ${thread.mode || "default mode"}`}
      >
        <Button size="sm" variant="outline" onClick={() => setRenaming(true)}>
          <Edit2 className="size-3.5 shrink-0" />
        </Button>
        <Button size="sm" variant="destructive" onClick={() => setDeleting(true)}>
          <Trash2 className="size-3.5 shrink-0" />
        </Button>
        <Button size="sm" variant="outline" asChild>
          <Link href={`/agents/${id}/export${proj}`}>
            <Download className="size-3.5 shrink-0" />
          </Link>
        </Button>
        <Button size="sm" variant="outline" onClick={() => setBranching({ turnIndex: thread.turns.length - 1, prompt: "", runner: thread.runner, role: thread.role })}>
          <GitBranch className="size-3.5 shrink-0" />
        </Button>
      </PageHeader>
      <div className="border-b px-4 py-2 bg-muted/30">
        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
          <dt className="text-muted-foreground">Agent</dt>
          <dd className="font-medium">{r.name}</dd>
          <dt className="text-muted-foreground">Role</dt>
          <dd className="font-medium capitalize">{thread.role}</dd>
          <dt className="text-muted-foreground">Mode</dt>
          <dd className="font-medium">{thread.mode || "default"}</dd>
          <dt className="text-muted-foreground">Turns</dt>
          <dd className="font-medium">{thread.turns.length}</dd>
          <dt className="text-muted-foreground">Started</dt>
          <dd className="font-medium text-muted-foreground">{relativeTime(thread.createdAt)}</dd>
          {thread.groupId && (
            <>
              <dt className="text-muted-foreground">Compare group</dt>
              <dd className="font-medium text-primary">side by side</dd>
            </>
          )}
        </dl>
      </div>
      <div className="flex-1 overflow-y-auto p-4" ref={bottom}>
        {thread.turns.map((turn, i) => (
          <AgentTurn key={turn.jobId} jobId={turn.jobId} prompt={turn.prompt} runnerId={thread.runner} onStatus={onStatus} />
        ))}
        {thread.events?.map((e) => (
          <EventCard key={e.id} threadId={thread.id} event={e} onAnswered={reload} />
        ))}
      </div>
      <div className="border-t p-3">
        <AgentJobs jobs={(started ?? []).filter((j) => j.threadId === thread.id)} />
        <div className="flex gap-2">
          <Input value={prompt} onChange={(e) => setPrompt(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} placeholder="Message the agent…" className="flex-1" disabled={busy} />
          <Button onClick={send} disabled={busy || working}>
            <Send className="size-4 shrink-0" />
          </Button>
        </div>
        {working && <p className="text-[11px] text-muted-foreground mt-1">Agent is working on the last message.</p>}
      </div>
      {renaming && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm">
          <div className="bg-card p-4 rounded-lg shadow-lg w-96">
            <h3 className="text-sm font-medium mb-3">Rename conversation</h3>
            <Input value={renameTitle} onChange={(e) => setRenameTitle(e.target.value)} defaultValue={thread.title} className="mb-3" />
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setRenaming(false)}>
                Cancel
              </Button>
              <Button onClick={doRename}>Rename</Button>
            </div>
          </div>
        </div>
      )}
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
                setDeleting(null);
                const res = await fetch(`/api/threads/${id}/delete${proj}`, { method: "DELETE" });
                if (!res.ok) return toast.error((await res.json()).error ?? "Could not delete");
                router.push(`/agents${proj}`);
              }}>
                Delete
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
