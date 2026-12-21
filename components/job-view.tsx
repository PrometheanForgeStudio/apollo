"use client";

import { ArrowRight, Bot, Play, Square } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { FileGrid } from "@/components/file-preview";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useJobStream } from "@/hooks/use-job-stream";
import { usePoll } from "@/hooks/use-poll";
import { fileKind, mentionedFiles } from "@/lib/files";
import type { Job, JobOutputs } from "@/lib/types";
import { cn } from "@/lib/utils";

export function elapsed(job: Job): string {
  const end = job.endedAt ? Date.parse(job.endedAt) : Date.now();
  const s = Math.max(0, Math.round((end - Date.parse(job.createdAt)) / 1000));
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

export function LogView({ log, className }: { log: string; className?: string }) {
  const ref = useRef<HTMLPreElement>(null);
  const [follow, setFollow] = useState(true);
  useEffect(() => {
    if (follow && ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [log, follow]);
  return (
    <pre
      ref={ref}
      onScroll={(e) => {
        const el = e.currentTarget;
        setFollow(el.scrollHeight - el.scrollTop - el.clientHeight < 40);
      }}
      className={cn("overflow-auto rounded-lg border bg-black/40 p-3 font-mono text-[11.5px] leading-relaxed whitespace-pre-wrap text-stone-300", className)}
    >
      {log.replace(/\x1b\[[0-9;]*m/g, "").replace(/\r(?!\n)/g, "\n") || "Waiting for output…"}
    </pre>
  );
}

export function projectFromUrl(): string {
  if (typeof window === "undefined") return "";
  const params = new URLSearchParams(window.location.search);
  return params.get("project") ?? "";
}

export function jobUrl(id: string): string {
  const project = projectFromUrl();
  return `/jobs/${id}${project ? `?project=${project}` : ""}`;
}

export function threadUrl(id: string): string {
  const project = projectFromUrl();
  return `/agents/${id}${project ? `?project=${project}` : ""}`;
}

export function apiJobUrl(id: string): string {
  const project = projectFromUrl();
  return `/api/jobs/${id}${project ? `?project=${project}` : ""}`;
}

/** Start a waiting heavy job now, alongside the one running. */
export function RunNowButton({ job }: { job: Job }) {
  const [open, setOpen] = useState(false);
  if (job.status !== "queued") return null;
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <Play /> Run now
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Run it alongside the heavy job?</DialogTitle>
            <DialogDescription>
              Heavy jobs wait for each other because two of them can fill the Mac&apos;s 16 GB and both may fail or crawl.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Let it wait</Button>
            <Button
              onClick={async () => {
                setOpen(false);
                const res = await fetch(`${apiJobUrl(job.id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "run-now" }) });
                if (res.ok) toast("Started");
                else toast.error((await res.json()).error ?? "Could not start it");
              }}
            >
              Run now
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** How far a running job has got, when its log says. */
export function JobProgress({ job }: { job: Job }) {
  const p = job.progress;
  if (job.status !== "running" || !p) return null;
  return (
    <div className="grid gap-1">
      {p.fraction !== null && <Progress value={Math.round(p.fraction * 100)} className="h-1.5" />}
      <div className="flex justify-between text-xs text-muted-foreground">
        <span className="truncate">{p.label}</span>
        {p.remaining && <span>about {p.remaining} left</span>}
      </div>
    </div>
  );
}

export function StopButton({ job }: { job: Job }) {
  const [open, setOpen] = useState(false);
  if (job.status !== "running" && job.status !== "queued") return null;
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <Square /> Stop
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Stop this job?</DialogTitle>
            <DialogDescription>
              {job.status === "queued"
                ? "It has not started yet; it will be taken off the queue."
                : `It has run for ${elapsed(job)}. A generation stopped halfway is lost and must start again.`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Keep it running</Button>
            <Button
              variant="destructive"
              onClick={async () => {
                setOpen(false);
                const res = await fetch(`${apiJobUrl(job.id)}`, { method: "DELETE" });
                if (res.ok) toast("Stopped");
                else toast.error("Could not stop it");
              }}
            >
              Stop it
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** Prefilled link to ask an agent about a job, e.g. why it failed. */
export function askAgentHref(job: Job, log: string): string {
  const tail = log.split("\n").slice(-60).join("\n");
  const prompt =
    job.status === "failed"
      ? `This Studio job failed. Find out why and tell me how to fix it.\n\nCommand: ${job.title}\nExit code: ${job.exitCode}\n\nEnd of its log:\n\`\`\`\n${tail}\n\`\`\``
      : `Look at what this Studio job did and tell me what to do next.\n\nCommand: ${job.title}\n\nEnd of its log:\n\`\`\`\n${tail}\n\`\`\``;
  const project = projectFromUrl();
  return `/agents?prompt=${encodeURIComponent(prompt)}&role=technical-artist${project ? `&project=${project}` : ""}`;
}

/** A tool job: its status, live log and the files it made, shown as they appear. */
export function JobView({ id, compact = false }: { id: string; compact?: boolean }) {
  const project = projectFromUrl();
  const proj = project ? `?project=${project}` : "";
  const { log, job: streamed } = useJobStream(id);
  const running = !streamed || streamed.status === "running" || streamed.status === "queued";
  const { data } = usePoll<{ job: Job; outputs: JobOutputs }>(`/api/jobs/${id}${proj}`, running ? 4000 : 0);
  // Once the job ends, read it again: its outputs are complete, and its follow-ups start within seconds.
  const ended = !!streamed && !running;
  const awaitingNext = ended && !!data?.job.then?.length && !data?.job.next;
  const { data: final } = usePoll<{ job: Job; outputs: JobOutputs }>(ended ? `/api/jobs/${id}?final${proj}` : null, awaitingNext ? 2500 : 0);
  const job = (ended ? final?.job : null) ?? streamed ?? data?.job ?? null;
  const outputs = final?.outputs ?? data?.outputs;
  const files = (outputs?.files ?? []).filter((f) => !f.path.startsWith("studio/"));
  const guessed = outputs?.method === "scan";
  const mentioned = mentionedFiles(log).filter((p) => !files.some((f) => f.path === p));
  const previewable = files.filter((f) => ["image", "model", "audio", "video"].includes(fileKind(f.path)));
  const otherFiles = files.filter((f) => !previewable.includes(f));

  if (!job) return <div className="h-40 animate-pulse rounded-lg bg-muted" />;
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={job.status} />
        {job.status === "queued" ? (
          <span className="text-xs text-muted-foreground">
            {job.queuePosition ? `number ${job.queuePosition} in the heavy queue` : "starting"}, for {elapsed(job)}
          </span>
        ) : (
          <span className="text-xs text-muted-foreground">{elapsed(job)}</span>
        )}
        {job.parentId && (
          <Link href={jobUrl(job.parentId)} className="text-xs text-muted-foreground underline-offset-2 hover:underline">
            started by an earlier job
          </Link>
        )}
        {job.exitCode !== undefined && job.exitCode !== null && job.status === "failed" && <span className="text-xs text-red-300">exit {job.exitCode}</span>}
        <div className="ml-auto flex gap-2">
          {compact && (
            <Button variant="ghost" size="sm" asChild><Link href={jobUrl(job.id)}>Open job</Link></Button>
          )}
          {job.status !== "running" && (
            <Button variant="outline" size="sm" asChild>
              <Link href={askAgentHref(job, log)}><Bot /> Ask an agent</Link>
            </Button>
          )}
          <RunNowButton job={job} />
          <StopButton job={job} />
        </div>
      </div>
      <JobProgress job={job} />
      {(job.next?.length || (job.then?.length && job.status !== "failed" && job.status !== "cancelled")) && (
        <section className="grid gap-1.5 rounded-lg border bg-card/50 p-3">
          <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Next</h3>
          {job.next
            ? job.next.map((n, i) => (
                <div key={i} className="flex items-center gap-2 text-sm">
                  <ArrowRight className="size-3.5 text-muted-foreground" />
                  {n.jobId ? (
                    <Link className="underline-offset-2 hover:underline" href={jobUrl(n.jobId)}>{n.title}</Link>
                  ) : n.threadId ? (
                    <Link className="underline-offset-2 hover:underline" href={threadUrl(n.threadId)}>{n.title}</Link>
                  ) : (
                    <span className="text-muted-foreground">{n.title}</span>
                  )}
                </div>
              ))
            : job.then!.map((t, i) => (
                <div key={i} className="flex items-center gap-2 text-sm text-muted-foreground">
                  <ArrowRight className="size-3.5" />
                  {t.type === "tool" ? `python -m tools ${t.args.join(" ")}` : t.reviewOf ? `a fresh ${t.runner} reviewer for ${t.reviewOf}` : `${t.runner} agent`}
                  <span className="text-xs">, when this one ends well</span>
                </div>
              ))}
        </section>
      )}
      {previewable.length > 0 && (
        <section className="grid gap-2">
          <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
            Made by this job ({previewable.length})
            {guessed && <span className="ml-2 normal-case tracking-normal" title="This job did not record its files, so these are files that changed while it ran">· guessed from times</span>}
          </h3>
          <FileGrid files={previewable} />
        </section>
      )}
      {mentioned.length > 0 && (
        <section className="grid gap-2">
          <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Named in the log</h3>
          <FileGrid files={mentioned.map((path) => ({ path }))} />
        </section>
      )}
      <LogView log={log} className={compact ? "max-h-72" : "max-h-[60vh] min-h-64"} />
      {otherFiles.length > 0 && !compact && (
        <section className="grid gap-2">
          <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Other files written</h3>
          <FileGrid files={otherFiles} />
        </section>
      )}
    </div>
  );
}
