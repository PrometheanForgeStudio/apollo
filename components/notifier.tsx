"use client";

import { Bell, BellOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import type { Job, Thread } from "@/lib/types";

const KEY = "studio.notify";

function notify(title: string, body: string, href: string) {
  toast(title, { description: body, action: { label: "Open", onClick: () => (location.href = href) } });
  if (document.visibilityState === "visible" || localStorage.getItem(KEY) !== "on") return;
  if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
  const n = new Notification(title, { body, tag: href });
  n.onclick = () => {
    window.focus();
    location.href = href;
  };
}

/**
 * Tells the owner when a job ends or an agent waits for them: a toast in the page, and a desktop
 * notification when the tab is in the background and they turned it on with the bell.
 */
export function Notifier() {
  const { data: jobs } = usePoll<Job[]>("/api/jobs?limit=40", 5000);
  const { data: threads } = usePoll<(Thread & { waiting: number })[]>("/api/threads", 5000);
  const seenJobs = useRef<Map<string, string> | null>(null);
  const seenWaiting = useRef<Map<string, number> | null>(null);
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- localStorage and Notification exist only in the browser
    setEnabled(localStorage.getItem(KEY) === "on" && typeof Notification !== "undefined" && Notification.permission === "granted");
  }, []);

  useEffect(() => {
    if (!jobs) return;
    const first = !seenJobs.current;
    const seen = (seenJobs.current ??= new Map());
    for (const job of jobs) {
      const before = seen.get(job.id);
      seen.set(job.id, job.status);
      if (first || before === job.status) continue;
      if ((before === "running" || before === "queued") && (job.status === "completed" || job.status === "failed")) {
        const href = job.kind === "agent" && job.threadId ? `/agents/${job.threadId}` : `/jobs/${job.id}`;
        notify(job.status === "completed" ? "Done" : "Failed", job.title, href);
      }
    }
  }, [jobs]);

  useEffect(() => {
    if (!threads) return;
    const first = !seenWaiting.current;
    const seen = (seenWaiting.current ??= new Map());
    for (const t of threads) {
      const before = seen.get(t.id) ?? 0;
      seen.set(t.id, t.waiting);
      if (!first && t.waiting > before) notify("An agent is waiting for you", t.title, `/agents/${t.id}`);
    }
  }, [threads]);

  return (
    <Button
      variant="ghost"
      size="icon"
      className="size-7"
      title={enabled ? "Desktop notifications are on" : "Turn on desktop notifications"}
      onClick={async () => {
        if (enabled) {
          localStorage.setItem(KEY, "off");
          setEnabled(false);
          return;
        }
        if (typeof Notification === "undefined") return toast.error("This browser has no notifications");
        const permission = await Notification.requestPermission();
        if (permission !== "granted") return toast.error("Notifications are blocked for this page in the browser");
        localStorage.setItem(KEY, "on");
        setEnabled(true);
        toast("You will be told when jobs end or an agent waits for you");
      }}
    >
      {enabled ? <Bell /> : <BellOff className="text-muted-foreground" />}
    </Button>
  );
}
