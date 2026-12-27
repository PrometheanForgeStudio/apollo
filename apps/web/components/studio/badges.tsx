import { useTranslation } from "react-i18next"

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

const LEVELS = {
  draft: ["badges.draft", "muted"],
  generated: ["badges.generated", "info"],
  processed: ["badges.processed", "info"],
  validated: ["badges.validated", "ok"],
  "engine-verified": ["badges.engineVerified", "ok"],
  exported: ["badges.exported", "primary"],
} as const satisfies Record<Level, readonly [string, Tone]>

export function LevelBadge({ level }: { level: Level }) {
  const { t } = useTranslation("studio")
  const [key, tone] = LEVELS[level] ?? LEVELS.draft
  return (
    <Toned tone={tone} title={t(`${key}Hint`)}>
      {t(key)}
    </Toned>
  )
}

const LICENCES = {
  "not-applicable": ["badges.yours", "ok"],
  "commercial-clear": ["badges.commercialOk", "ok"],
  conditional: ["badges.conditional", "warn"],
  unknown: ["badges.unknown", "muted"],
  "non-commercial": ["badges.nonCommercial", "bad"],
  "territory-restricted": ["badges.territoryRestricted", "bad"],
} as const satisfies Record<Classification, readonly [string, Tone]>

export function LicenceBadge({
  classification,
}: {
  classification: Classification | null | undefined
}) {
  const { t } = useTranslation("studio")
  const [key, tone] = LICENCES[classification ?? "unknown"] ?? LICENCES.unknown
  return (
    <Toned tone={tone} title={t(`${key}Hint`)}>
      {t(key)}
    </Toned>
  )
}

const FIT = {
  suitable: ["badges.suitable", "ok"],
  reduced: ["badges.reduced", "warn"],
  "not-installed": ["badges.notInstalled", "muted"],
  "other-machine": ["badges.otherMachine", "info"],
  external: ["badges.external", "info"],
  unsupported: ["badges.unsupported", "bad"],
} as const satisfies Record<AssessmentLevel, readonly [string, Tone]>

export function FitBadge({ level }: { level: AssessmentLevel }) {
  const { t } = useTranslation("studio")
  const [key, tone] = FIT[level] ?? FIT["not-installed"]
  return <Toned tone={tone}>{t(key)}</Toned>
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
