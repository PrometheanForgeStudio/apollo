"use client";

/** The Studio's push channel (/api/events), shared by every hook on the page. */
type Listener = (changed: string[]) => void;

const listeners = new Set<Listener>();
let source: EventSource | null = null;
let connected = false;

function open() {
  if (source || typeof window === "undefined") return;
  source = new EventSource("/api/events");
  source.addEventListener("hello", () => (connected = true));
  source.addEventListener("change", (e) => {
    const changed = JSON.parse((e as MessageEvent).data) as string[];
    for (const fn of listeners) fn(changed);
  });
  source.onerror = () => {
    connected = false;
    source?.close();
    source = null;
    if (listeners.size) setTimeout(open, 3000);
  };
}

export function subscribe(fn: Listener): () => void {
  listeners.add(fn);
  open();
  return () => {
    listeners.delete(fn);
    if (!listeners.size) {
      source?.close();
      source = null;
      connected = false;
    }
  };
}

/** Pushes are arriving: polling can slow down. */
export function isLive(): boolean {
  return connected;
}
