import type { LicenceSummary } from "./licences"
import type { PlanRow } from "./pipelines"

export type Level =
  | "draft"
  | "generated"
  | "processed"
  | "validated"
  | "engine-verified"
  | "exported"
export type VersionStatus =
  | "planned"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "interrupted"
  | "awaiting-approval"
  | "rejected"

export type Artifact = {
  name: string
  kind: string
  path: string
  sha256: string
  bytes: number
  stage: string
  provider: string
  provider_version: string | null
  model: string | null
  seed: number | null
  parents: string[]
  licence: LicenceSummary
  created_at: string
}

export type StageState = {
  /** The chat an agent step waits in for a person, while it does. */
  waiting?: { chat: string }
  status:
    | "pending"
    | "running"
    | "completed"
    | "failed"
    | "skipped"
    | "cancelled"
    | "awaiting-approval"
    | "rejected"
  started_at?: string
  ended_at?: string
  seconds?: number
  /** The earlier version these outputs were copied from. */
  from?: string
  /** Copied because nothing that goes into the stage had changed. */
  cached?: boolean
  /** Set when later runs may reuse what this stage made. */
  cache?: string
  attempts?: number
  error?: string | null
  reason?: string
  log?: string
  provider?: string
  metadata?: Record<string, unknown>
  approval?: "before" | "after" | null // this stage is a human approval gate
}

export type NoteState = "open" | "waiting" | "changed" | "done" | "declined"

export type Note = {
  id: string
  version: string
  text: string
  point: [number, number, number] | null
  status: "open" | "done" | "declined"
  state: NoteState
  changed_in: string | null
  screenshot?: boolean
  closeup?: boolean
  normal?: [number, number, number]
  object?: string
  material?: string
  node?: string
  local?: [number, number, number]
  camera?: {
    position: [number, number, number]
    target: [number, number, number]
  }
  created_at?: string
  replies: { by: string; text: string; at: string }[]
}

export type VersionRecord = {
  asset_id: string
  version: string
  parent: string | null
  pipeline: string
  /** Set when an agent asked for this run: it waits for a person before anything happens. */
  requested_by?: string
  params: Record<string, unknown>
  status: VersionStatus
  interrupted?: boolean
  level: Level
  created_at: string
  started_at: string | null
  ended_at: string | null
  plan: PlanRow[]
  stages: Record<string, StageState>
  artifacts: Record<string, Artifact>
  validation: {
    profile: string
    passed: boolean
    counts: Counts
    report: string
  } | null
  engine_validation?: {
    engine: string
    passed: boolean
    counts: Counts
    report: string
  } | null
  licence: LicenceSummary | null
  main_artifact?: string
  exported?: boolean
  error: string | null
  dir?: string
  approvals: Approval[]
  /** The graph this version was made from, when it came from a workflow file. */
  workflow?: { nodes: { id: string; type: string }[] }
  /** The graph a built-in or scripted version was made from, where it was written down. */
  graph?: { nodes: { id: string; type: string }[] }
}

export type Counts = {
  error: number
  warning: number
  info: number
  skipped: number
}

export type Approval = {
  stage_id: string
  when: "before" | "after"
  state: "pending" | "approved" | "rejected"
  note: string | null
  at: string | null
}

export type ValidationCheck = {
  id: string
  label: string
  severity: "error" | "warning" | "info"
  status: "pass" | "fail" | "skip"
  measured: unknown
  expected: unknown
  message: string
}
export type ValidationReport = {
  profile: string
  target: string
  passed: boolean
  counts: Counts
  checks: ValidationCheck[]
}

export type Gate = Approval & {
  asset: string
  asset_name: string
  version: string
}
