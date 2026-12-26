import { Badge } from "@workspace/ui/components/badge"
import { cn } from "@workspace/ui/lib/utils"

import type { AssessmentLevel, Classification, Level } from "@/lib/studio/types"

export const TONE = {
  ok: "border-emerald-600/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  warn: "border-amber-600/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  bad: "border-destructive/40 bg-destructive/10 text-destructive",
  info: "border-sky-600/40 bg-sky-500/10 text-sky-700 dark:text-sky-300",
  muted: "text-muted-foreground",
  primary: "border-primary/40 bg-primary/10 text-primary",
} as const
type Tone = keyof typeof TONE

function Toned({
  tone,
  title,
  children,
}: {
  tone: Tone
  title?: string
  children: React.ReactNode
}) {
  return (
    <Badge
      variant="outline"
      title={title}
      className={cn("gap-1.5", TONE[tone])}
    >
      {children}
    </Badge>
  )
}

const LEVELS: Record<Level, [string, Tone, string]> = {
  draft: ["Draft", "muted", "Nothing made yet"],
  generated: [
    "Generated",
    "info",
    "A provider made the source; not processed or checked",
  ],
  processed: ["Processed", "info", "Cleaned up; not validated"],
  validated: [
    "Validated",
    "ok",
    "Passed every error-level check of its profile",
  ],
  "engine-verified": [
    "Engine-verified",
    "ok",
    "The game engine imported and loaded it",
  ],
  exported: [
    "Exported",
    "primary",
    "Validated, engine-verified and packaged with its manifest",
  ],
}

export function LevelBadge({ level }: { level: Level }) {
  const [label, tone, hint] = LEVELS[level] ?? LEVELS.draft
  return (
    <Toned tone={tone} title={hint}>
      {label}
    </Toned>
  )
}

const LICENCES: Record<Classification, [string, Tone, string]> = {
  "not-applicable": [
    "Yours",
    "ok",
    "Made with tools that claim no rights over the output",
  ],
  "commercial-clear": [
    "Commercial OK",
    "ok",
    "Every component verified for commercial use",
  ],
  conditional: [
    "Conditions",
    "warn",
    "Commercial use allowed with conditions (attribution, revenue cap...)",
  ],
  unknown: [
    "Rights unknown",
    "muted",
    "Nobody has verified the rights: not cleared",
  ],
  "non-commercial": [
    "Non-commercial",
    "bad",
    "Not licensed for a commercial game: approval needed",
  ],
  "territory-restricted": [
    "Territory-restricted",
    "bad",
    "Licence excludes some territories: approval needed",
  ],
}

export function LicenceBadge({
  classification,
}: {
  classification: Classification | null | undefined
}) {
  const [label, tone, hint] =
    LICENCES[classification ?? "unknown"] ?? LICENCES.unknown
  return (
    <Toned tone={tone} title={hint}>
      {label}
    </Toned>
  )
}

const FIT: Record<AssessmentLevel, [string, Tone]> = {
  suitable: ["Runs here", "ok"],
  reduced: ["Runs here, slowly", "warn"],
  "not-installed": ["Not installed", "muted"],
  "other-machine": ["Needs another machine", "info"],
  external: ["Remote service", "info"],
  unsupported: ["Blocked", "bad"],
}

export function FitBadge({ level }: { level: AssessmentLevel }) {
  const [label, tone] = FIT[level] ?? FIT["not-installed"]
  return <Toned tone={tone}>{label}</Toned>
}

const STATUS: Record<string, Tone> = {
  running: "primary",
  completed: "ok",
  approved: "ok",
  failed: "bad",
  rejected: "bad",
  lost: "bad",
  interrupted: "warn",
  "awaiting-approval": "warn",
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <Toned tone={STATUS[status] ?? "muted"}>
      {status === "running" && (
        <span className="size-1.5 animate-pulse rounded-full bg-primary" />
      )}
      <span className="capitalize">{status.replace("-", " ")}</span>
    </Toned>
  )
}
