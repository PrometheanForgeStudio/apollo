"use client";

import { useCallback, useEffect, useState } from "react";
import { isLive, subscribe } from "@/lib/live";

type State<T> = { url: string | null; data: T | null; error: string | null };

/**
 * Fetch JSON now, again when the Studio pushes a change (for a polling hook), and every `ms` (0: once)
 * while the page is visible. While pushes arrive, the timer runs five times slower as a fallback.
 */
export function usePoll<T>(url: string | null, ms = 3000) {
  const [state, setState] = useState<State<T>>({ url, data: null, error: null });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!url) return;
    let cancelled = false;
    const load = async () => {
      try {
        const res = await fetch(url, { cache: "no-store" });
        const body = await res.json();
        if (cancelled) return;
        setState((prev) =>
          res.ok
            ? { url, data: body, error: null }
            : { url, data: prev.url === url ? prev.data : null, error: body.error ?? res.statusText },
        );
      } catch (e) {
        if (!cancelled) setState((prev) => ({ url, data: prev.url === url ? prev.data : null, error: (e as Error).message }));
      }
    };
    load();
    let last = Date.now();
    const timer = ms
      ? setInterval(() => {
          if (document.visibilityState !== "visible") return;
          if (isLive() && Date.now() - last < ms * 5) return;
          last = Date.now();
          load();
        }, ms)
      : undefined;
    let soon: ReturnType<typeof setTimeout> | undefined;
    const unsubscribe = ms
      ? subscribe(() => {
          clearTimeout(soon);
          soon = setTimeout(() => {
            last = Date.now();
            load();
          }, 150);
        })
      : undefined;
    return () => {
      cancelled = true;
      clearInterval(timer);
      clearTimeout(soon);
      unsubscribe?.();
    };
  }, [url, ms, tick]);

  const reload = useCallback(async () => setTick((t) => t + 1), []);
  const current = state.url === url;
  return { data: current ? state.data : null, error: current ? state.error : null, reload };
}
