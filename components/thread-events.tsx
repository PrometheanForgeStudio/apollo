"use client";

import { Check, Eye, MessageCircleQuestion, ShieldQuestion, Wrench, X, Loader2, AlertTriangle, Terminal } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { FileGrid } from "@/components/file-preview";
import { JobProgress } from "@/components/job-view";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { Job, ThreadEvent } from "@/lib/types";
import { cn } from "@/lib/utils";

async function answer(threadId: string, eventId: string, body: { text: string; allow?: boolean }) {
  const res = await fetch(`/api/threads/${threadId}/events/${eventId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json()).error ?? "Could not answer");
}

function describeInput(input: unknown): string {
  const i = (input ?? {}) as Record<string, unknown>;
  const main = i.command ?? i.file_path ?? i.url ?? i.pattern ?? i.path;
  return main ? String(main) : JSON.stringify(input, null, 2);
}

function formatCost(cost?: number): string {
  if (!cost) return "";
  return cost < 0.01 ? `<$0.01` : `$${cost.toFixed(2)}`;
}

function formatDuration(sec?: number): string {
  if (!sec) return "";
  if (sec < 60) return `${sec.toFixed(1)}s`;
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m}m ${s}s`;
}

/** Something an agent showed the owner, asked them, or asks permission for. */
export function EventCard({ threadId, event, onAnswered }: { threadId: string; event: ThreadEvent; onAnswered: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const send = async (body: { text: string; allow?: boolean }) => {
    setBusy(true);
    try {
      await answer(threadId, event.id, body);
      onAnswered();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const open = !event.answer && (event.type === "ask" || event.type === "permission");
  const Icon = event.type === "show" ? Eye : event.type === "ask" ? MessageCircleQuestion : event.type === "permission" ? ShieldQuestion : event.type === "progress" ? Loader2 : event.type === "error" ? AlertTriangle : Terminal;
  const heading = event.type === "show" ? "Shows you" : event.type === "ask" ? "Asks you" : event.type === "permission" ? "Asks permission" : event.type === "progress" ? "Progress" : event.type === "error" ? "Error" : "Tool result";
  return (
    <div className={cn("grid gap-2 rounded-lg border p-3", open ? "border-primary/50 bg-primary/5" : event.type === "error" ? "border-destructive/50 bg-destructive/5" : "bg-card/40")}>
      <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
        <Icon className={cn("size-4", open && "text-primary", event.type === "error" && "text-destructive")} />
        {heading}
        {event.progress !== undefined && <span className="text-primary">{Math.round(event.progress)}%</span>}
        {event.step && <span className="text-muted-foreground">{event.step}</span>}
        {(event.costUsd || event.durationSec) && (
          <span className="ml-auto font-mono text-[10px] text-muted-foreground">
            {formatCost(event.costUsd)}{event.costUsd && event.durationSec ? " · " : ""}{formatDuration(event.durationSec)}
          </span>
        )}
        <span className="ml-auto font-normal">{new Date(event.at).toLocaleTimeString()}</span>
      </div>
      {event.type === "permission" ? (
        <div className="grid gap-1">
          <span className="text-sm">
            Use <span className="font-mono">{event.text}</span>
          </span>
          <pre className="max-h-48 overflow-auto rounded bg-black/30 p-2 font-mono text-[11px] whitespace-pre-wrap">{describeInput(event.input)}</pre>
        </div>
      ) : event.type === "progress" ? (
        <div className="grid gap-1.5">
          {event.step && <p className="text-sm">{event.step}</p>}
          {event.progress !== undefined && (
            <div className="h-2 rounded-full bg-muted">
              <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, Math.max(0, event.progress))}%` }} />
            </div>
          )}
        </div>
      ) : event.type === "error" ? (
        <div className="grid gap-1">
          <p className="text-sm text-destructive">{event.text}</p>
          {event.error && <pre className="max-h-48 overflow-auto rounded bg-black/30 p-2 font-mono text-[11px] whitespace-pre-wrap text-destructive">{event.error}</pre>}
        </div>
      ) : event.type === "tool_result" ? (
        <div className="grid gap-1">
          <p className="text-sm">{event.text}</p>
          {event.result && <pre className="max-h-48 overflow-auto rounded bg-black/30 p-2 font-mono text-[11px] whitespace-pre-wrap">{event.result}</pre>}
          <span className="text-xs font-medium" style={{ color: event.success ? "var(--success)" : "var(--destructive)" }}>
            {event.success ? "Success" : "Failed"}
          </span>
        </div>
      ) : (
        event.text && <p className="text-sm whitespace-pre-wrap">{event.text}</p>
      )}
      {!!event.paths?.length && <FileGrid files={event.paths.map((path) => ({ path }))} />}
      {event.answer ? (
        <p className="text-xs text-muted-foreground">
          {event.type === "permission" ? (event.answer.allow ? "You allowed it" : "You denied it") : `You answered: ${event.answer.text}`}
          {event.type === "ask" && !event.delivered && " (sent when its turn ends)"}
        </p>
      ) : event.type === "permission" ? (
        <div className="flex gap-2">
          <Button size="sm" disabled={busy} onClick={() => send({ text: "", allow: true })}>
            <Check /> Allow
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => send({ text: text || "The owner said no.", allow: false })}>
            <X /> Deny
          </Button>
          <input
            className="min-w-0 flex-1 rounded-md border bg-transparent px-2 text-xs"
            placeholder="Why not (optional, the agent reads it)"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </div>
      ) : event.type === "ask" ? (
        <div className="grid gap-2">
          {!!event.options?.length && (
            <div className="flex flex-wrap gap-2">
              {event.options.map((o) => (
                <Button key={o} size="sm" variant="outline" disabled={busy} onClick={() => send({ text: o })}>
                  {o}
                </Button>
              ))}
            </div>
          )}
          <div className="flex items-end gap-2">
            <Textarea rows={2} value={text} onChange={(e) => setText(e.target.value)} placeholder="Your answer" />
            <Button size="sm" disabled={busy || !text.trim()} onClick={() => send({ text })}>
              Answer
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** Tool jobs an agent started through `python -m tools studio run`. */
export function AgentJobs({ jobs }: { jobs: Job[] }) {
  if (!jobs.length) return null;
  return (
    <div className="grid gap-1.5 rounded-lg border bg-card/40 p-3">
      <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Jobs this agent started</h3>
      {jobs.map((job) => (
        <div key={job.id} className="grid gap-1">
          <div className="flex items-center gap-2 text-xs">
            <Wrench className="size-3.5 text-muted-foreground" />
            <Link href={`/jobs/${job.id}`} className="truncate font-mono hover:text-primary">
              {job.title}
            </Link>
            <StatusBadge status={job.status} className="ml-auto" />
          </div>
          <JobProgress job={job} />
        </div>
      ))}
    </div>
  );
}
