import { Badge } from "@/components/ui/badge";
import type { AssessmentLevel, Classification, Level, VersionStatus } from "@/lib/studio-types";
import { cn } from "@/lib/utils";

const LEVELS: Record<Level, { label: string; cls: string; hint: string }> = {
  draft: { label: "Draft", cls: "bg-muted text-muted-foreground", hint: "Nothing made yet" },
  generated: { label: "Generated", cls: "bg-sky-500/10 text-sky-300 border-sky-500/30", hint: "A provider made the source; not processed or checked" },
  processed: { label: "Processed", cls: "bg-violet-500/10 text-violet-300 border-violet-500/30", hint: "Cleaned up; not validated" },
  validated: { label: "Validated", cls: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30", hint: "Passed every error-level check of its profile" },
  "engine-verified": { label: "Engine-verified", cls: "bg-emerald-500/20 text-emerald-200 border-emerald-500/40", hint: "The game engine imported and loaded it" },
  exported: { label: "Exported", cls: "bg-primary/15 text-primary border-primary/40", hint: "Validated, engine-verified and packaged with its manifest" },
};

export function LevelBadge({ level, className }: { level: Level; className?: string }) {
  const l = LEVELS[level] ?? LEVELS.draft;
  return <Badge variant="outline" title={l.hint} className={cn(l.cls, className)}>{l.label}</Badge>;
}

const LICENCES: Record<Classification, { label: string; cls: string; hint: string }> = {
  "not-applicable": { label: "Yours", cls: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30", hint: "Made with tools that claim no rights over the output" },
  "commercial-clear": { label: "Commercial OK", cls: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30", hint: "Every component verified for commercial use" },
  conditional: { label: "Conditions", cls: "bg-amber-500/10 text-amber-300 border-amber-500/30", hint: "Commercial use allowed with conditions (attribution, revenue cap...)" },
  unknown: { label: "Rights unknown", cls: "bg-stone-500/10 text-stone-300 border-stone-500/30", hint: "Nobody has verified the rights: not cleared" },
  "non-commercial": { label: "Non-commercial", cls: "bg-destructive/15 text-red-300 border-destructive/40", hint: "Cannot be used in a commercial game" },
  "territory-restricted": { label: "Territory-restricted", cls: "bg-destructive/15 text-red-300 border-destructive/40", hint: "Licence excludes a territory you need" },
};

export function LicenceBadge({ classification, className }: { classification: Classification | null | undefined; className?: string }) {
  const l = LICENCES[classification ?? "unknown"] ?? LICENCES.unknown;
  return <Badge variant="outline" title={l.hint} className={cn(l.cls, className)}>{l.label}</Badge>;
}

const FIT: Record<AssessmentLevel, { label: string; cls: string }> = {
  suitable: { label: "Runs here", cls: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30" },
  reduced: { label: "Runs here, slowly", cls: "bg-amber-500/10 text-amber-300 border-amber-500/30" },
  "not-installed": { label: "Not installed", cls: "bg-stone-500/10 text-stone-300 border-stone-500/30" },
  "other-machine": { label: "Needs another machine", cls: "bg-sky-500/10 text-sky-300 border-sky-500/30" },
  external: { label: "Remote service", cls: "bg-violet-500/10 text-violet-300 border-violet-500/30" },
  unsupported: { label: "Blocked", cls: "bg-destructive/15 text-red-300 border-destructive/40" },
};

export function FitBadge({ level, className }: { level: AssessmentLevel; className?: string }) {
  const f = FIT[level] ?? FIT["not-installed"];
  return <Badge variant="outline" className={cn(f.cls, className)}>{f.label}</Badge>;
}

const STATUS: Record<VersionStatus | "pending" | "skipped" | "interrupted", string> = {
  planned: "bg-muted text-muted-foreground",
  pending: "bg-muted text-muted-foreground",
  running: "bg-primary/15 text-primary border-primary/30",
  completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  failed: "bg-destructive/15 text-red-300 border-destructive/40",
  cancelled: "bg-muted text-muted-foreground",
  interrupted: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  skipped: "bg-stone-500/10 text-stone-300 border-stone-500/30",
  "awaiting-approval": "bg-amber-500/10 text-amber-300 border-amber-500/30",
  rejected: "bg-destructive/15 text-red-300 border-destructive/40",
};

export function RunStatus({ status, className }: { status: keyof typeof STATUS; className?: string }) {
  const interrupted = status === "interrupted";
  return (
    <Badge variant="outline" className={cn("gap-1.5 capitalize", STATUS[status], className)}>
      {status === "running" && <span className="size-1.5 animate-pulse rounded-full bg-primary" />}
      {interrupted && <span className="size-1.5 rounded-full bg-amber-400" />}
      {status}
    </Badge>
  );
}
