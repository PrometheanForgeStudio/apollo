"use client";

import { useEffect, useState } from "react";
import type { Job } from "@/lib/types";

type State = { id: string | null; log: string; job: Job | null };

/** A job's whole log, growing as it is written, and its status. */
export function useJobStream(id: string | null) {
  const [state, setState] = useState<State>({ id, log: "", job: null });

  useEffect(() => {
    if (!id) return;
    let offset = 0;
    let source: EventSource | null = null;
    let stopped = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const update = (patch: (prev: State) => Partial<State>) =>
      setState((prev) => {
        const base = prev.id === id ? prev : { id, log: "", job: null };
        return { ...base, ...patch(base) };
      });
    const connect = () => {
      source = new EventSource(`/api/jobs/${id}/stream?from=${offset}`);
      source.addEventListener("log", (e) => {
        const { text, offset: next } = JSON.parse((e as MessageEvent).data);
        offset = next;
        update((prev) => ({ log: prev.log + text }));
      });
      source.addEventListener("status", (e) => {
        const job = JSON.parse((e as MessageEvent).data) as Job;
        update(() => ({ job }));
        if (job.status !== "running" && job.status !== "queued") {
          stopped = true;
          source?.close();
        }
      });
      source.onerror = () => {
        source?.close();
        if (!stopped) retry = setTimeout(connect, 1500);
      };
    };
    connect();
    return () => {
      stopped = true;
      clearTimeout(retry);
      source?.close();
    };
  }, [id]);

  return state.id === id ? { log: state.log, job: state.job } : { log: "", job: null };
}
