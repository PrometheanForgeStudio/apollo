"use client";

import { ChevronRight, CircleAlert, Wrench, Loader2, AlertTriangle, Terminal } from "lucide-react";
import { useEffect } from "react";
import Markdown from "react-markdown";
import { FileGrid } from "@/components/file-preview";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useJobStream } from "@/hooks/use-job-stream";
import { mentionedFiles } from "@/lib/files";
import { runner, type Block, type ToolBlock } from "@/lib/runners";
import type { Job } from "@/lib/types";
import { cn } from "@/lib/utils";

function toolSummary(name: string, input: unknown): string {
  const i = (input ?? {}) as Record<string, unknown>;
  const pick = i.description ?? i.command ?? i.file_path ?? i.pattern ?? i.prompt ?? i.url ?? i.query;
  const short = name.replace(/^mcp__/, "").replace(/__/g, " · ");
  return pick ? `${short}: ${String(pick).split("\n")[0].slice(0, 140)}` : short;
}

function ToolCall({ block }: { block: ToolBlock }) {
  const files = block.result ? mentionedFiles(block.result) : [];
  return (
    <Collapsible className="rounded-md border bg-card/40 text-xs">
      <CollapsibleTrigger className="group flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-muted-foreground hover:text-foreground">
        <ChevronRight className="size-3.5 shrink-0 transition group-data-[state=open]:rotate-90" />
        {block.error ? <CircleAlert className="size-3.5 shrink-0 text-red-300" /> : <Wrench className="size-3.5 shrink-0" />}
        <span className="truncate font-mono">{toolSummary(block.name, block.input)}</span>
        {block.result === undefined && <span className="ml-auto size-1.5 shrink-0 animate-pulse rounded-full bg-primary" />}
      </CollapsibleTrigger>
      <CollapsibleContent className="grid gap-2 border-t px-2.5 py-2">
        <pre className="max-h-60 overflow-auto font-mono text-[11px] whitespace-pre-wrap text-muted-foreground">{JSON.stringify(block.input, null, 2)}</pre>
        {block.result !== undefined && (
          <pre className={cn("max-h-72 overflow-auto rounded bg-black/30 p-2 font-mono text-[11px] whitespace-pre-wrap", block.error && "text-red-300")}>
            {block.result.slice(0, 20000)}
          </pre>
        )}
        {files.length > 0 && <FileGrid files={files.map((path) => ({ path }))} />}
      </CollapsibleContent>
    </Collapsible>
  );
}

function ProgressBlock({ block }: { block: Extract<Block, { type: "progress" }> }) {
  return (
    <div className="flex items-center gap-2 text-xs text-muted-foreground">
      <Loader2 className="size-3.5 shrink-0 animate-spin text-primary" />
      <span>{block.step}</span>
      {block.progress !== undefined && (
        <div className="w-32 h-2 rounded-full bg-muted ml-auto">
          <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, Math.max(0, block.progress))}%` }} />
        </div>
      )}
      {block.costUsd && <span className="font-mono">$${block.costUsd.toFixed(2)}</span>}
      {block.durationSec && <span className="font-mono">${block.durationSec}s</span>}
    </div>
  );
}

function ErrorBlock({ block }: { block: Extract<Block, { type: "error" }> }) {
  return (
    <div className="rounded-md border border-destructive/50 bg-destructive/5 p-2 text-xs text-destructive">
      <div className="flex items-center gap-1.5">
        <AlertTriangle className="size-3.5 shrink-0" />
        <span className="font-medium">{block.text}</span>
      </div>
      {block.detail && <pre className="mt-1 font-mono text-[10px] whitespace-pre-wrap">{block.detail}</pre>}
    </div>
  );
}

function ToolResultBlock({ block }: { block: Extract<Block, { type: "tool_result" }> }) {
  const files = mentionedFiles(block.result);
  return (
    <Collapsible className={cn("rounded-md border bg-card/40 text-xs", !block.success && "border-destructive/50")}>
      <CollapsibleTrigger className="group flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-muted-foreground hover:text-foreground">
        <ChevronRight className="size-3.5 shrink-0 transition group-data-[state=open]:rotate-90" />
        {block.success ? <Terminal className="size-3.5 shrink-0 text-green-300" /> : <CircleAlert className="size-3.5 shrink-0 text-red-300" />}
        <span className="truncate font-mono">{block.name}</span>
        <span className="ml-auto text-[10px] font-medium" style={{ color: block.success ? "var(--success)" : "var(--destructive)" }}>
          {block.success ? "Success" : "Failed"}
        </span>
      </CollapsibleTrigger>
      <CollapsibleContent className="grid gap-2 border-t px-2.5 py-2">
        <pre className="max-h-72 overflow-auto rounded bg-black/30 p-2 font-mono text-[11px] whitespace-pre-wrap">{block.result.slice(0, 20000)}</pre>
        {files.length > 0 && <FileGrid files={files.map((path) => ({ path }))} />}
        {(block.costUsd || block.durationSec) && (
          <p className="text-[10px] text-muted-foreground font-mono">
            {block.costUsd ? `$${block.costUsd.toFixed(2)}` : ""}{block.costUsd && block.durationSec ? " · " : ""}{block.durationSec ? `${block.durationSec}s` : ""}
          </p>
        )}
      </CollapsibleContent>
    </Collapsible>
  );
}

/** One agent turn: the owner's message, then the agent's work and reply as it streams. */
export function AgentTurn({ jobId, prompt, runnerId, onStatus }: { jobId: string; prompt: string; runnerId: string; onStatus?: (job: Job) => void }) {
  const { log, job } = useJobStream(jobId);
  useEffect(() => {
    if (job && onStatus) onStatus(job);
  }, [job, onStatus]);
  const blocks = runner(runnerId).parse(log);
  const texts = blocks
    .filter((b): b is { type: "text"; text: string } => b.type === "text")
    .map((b) => b.text)
    .join("\n");
  const files = mentionedFiles(texts);
  const result = blocks.find((b) => b.type === "result") as Extract<Block, { type: "result" }> | undefined;
  const init = blocks.find((b) => b.type === "init") as Extract<Block, { type: "init" }> | undefined;

  return (
    <div className="grid gap-3">
      <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-primary/15 px-4 py-2.5 text-sm whitespace-pre-wrap">{prompt}</div>
      <div className="grid gap-2">
        {init && (
          <p className="text-[11px] text-muted-foreground">
            {runner(runnerId).name} · {init.model}
            {init.detail && <span className={init.detail.includes("not connected") ? "text-amber-300" : ""}> · {init.detail}</span>}
          </p>
        )}
        {blocks.map((b, i) => {
          if (b.type === "text")
            return (
              <div key={i} className="prose prose-sm max-w-none prose-invert prose-pre:bg-black/40 prose-code:before:content-none prose-code:after:content-none">
                <Markdown>{b.text}</Markdown>
              </div>
            );
          if (b.type === "tool") return <ToolCall key={b.id} block={b} />;
          if (b.type === "progress") return <ProgressBlock key={i} block={b} />;
          if (b.type === "error") return <ErrorBlock key={i} block={b} />;
          if (b.type === "tool_result") return <ToolResultBlock key={i} block={b} />;
          if (b.type === "raw")
            return (
              <pre key={i} className="font-mono text-[11px] whitespace-pre-wrap text-amber-300">
                {b.text}
              </pre>
            );
          return null;
        })}
        {files.length > 0 && <FileGrid files={files.map((path) => ({ path }))} />}
        {job?.status === "running" && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="size-1.5 animate-pulse rounded-full bg-primary" /> Working…
          </div>
        )}
        {result && (
          <p className={cn("text-[11px] text-muted-foreground", result.error && "text-red-300")}>
            {result.error ? "Ended with an error" : "Done"}
            {result.seconds !== undefined && ` · ${result.seconds}s`}
            {result.cost !== undefined && ` · $${result.cost.toFixed(2)}`}
          </p>
        )}
        {job && job.status !== "running" && !result && <p className="text-[11px] text-red-300">The agent stopped without a reply ({job.status}).</p>}
      </div>
    </div>
  );
}
