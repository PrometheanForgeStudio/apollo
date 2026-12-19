"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AgentTurn } from "@/components/agent-transcript";
import { PageHeader } from "@/components/page-header";
import { EventCard } from "@/components/thread-events";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import { runner } from "@/lib/runners";
import type { Thread } from "@/lib/types";

/** The same message sent to several agents, their answers side by side. */
function Compare() {
  const group = useSearchParams().get("group");
  const { data: threads, reload } = usePoll<Thread[]>(group ? `/api/threads?group=${group}` : null, 5000);
  if (!group) return <p className="p-4 text-sm text-muted-foreground">Start a comparison from Agents.</p>;
  const sorted = [...(threads ?? [])].sort((a, b) => a.runner.localeCompare(b.runner));
  return (
    <>
      <PageHeader title="Compare agents" description={sorted[0]?.title ?? "…"} />
      <div className="grid gap-4 p-4" style={{ gridTemplateColumns: `repeat(${Math.max(sorted.length, 1)}, minmax(320px, 1fr))` }}>
        {sorted.map((t) => (
          <section key={t.id} className="grid min-w-0 content-start gap-3 rounded-lg border p-3">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-medium">{runner(t.runner).name}</h2>
              <Button variant="ghost" size="sm" className="ml-auto" asChild>
                <Link href={`/agents/${t.id}`}>Continue this one</Link>
              </Button>
            </div>
            {t.turns.map((turn) => (
              <div key={turn.jobId} className="grid gap-3">
                <AgentTurn jobId={turn.jobId} prompt={turn.prompt} runnerId={t.runner} />
                {(t.events ?? [])
                  .filter((e) => e.jobId === turn.jobId)
                  .map((e) => (
                    <EventCard key={e.id} threadId={t.id} event={e} onAnswered={reload} />
                  ))}
              </div>
            ))}
          </section>
        ))}
      </div>
    </>
  );
}

export default function ComparePage() {
  return (
    <div className="overflow-x-auto">
      <Suspense>
        <Compare />
      </Suspense>
    </div>
  );
}
