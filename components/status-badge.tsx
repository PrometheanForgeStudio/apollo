import { Badge } from "@/components/ui/badge";
import type { JobStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const STYLES: Record<JobStatus, string> = {
  queued: "bg-sky-500/10 text-sky-300 border-sky-500/30",
  running: "bg-primary/15 text-primary border-primary/30",
  completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  failed: "bg-destructive/15 text-red-300 border-destructive/40",
  cancelled: "bg-muted text-muted-foreground",
  lost: "bg-amber-500/10 text-amber-300 border-amber-500/30",
};

const LABELS: Record<JobStatus, string> = {
  queued: "Waiting its turn",
  running: "Running",
  completed: "Done",
  failed: "Failed",
  cancelled: "Stopped",
  lost: "Ended, result unknown",
};

export function StatusBadge({ status, className }: { status: JobStatus; className?: string }) {
  return (
    <Badge variant="outline" className={cn("gap-1.5", STYLES[status], className)}>
      {status === "running" && <span className="size-1.5 animate-pulse rounded-full bg-primary" />}
      {LABELS[status]}
    </Badge>
  );
}
