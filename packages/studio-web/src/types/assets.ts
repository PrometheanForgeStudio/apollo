export type Classification =
  | "not-applicable"
  | "commercial-clear"
  | "conditional"
  | "unknown"
  | "non-commercial"
  | "territory-restricted"

export type LicenceRecord = {
  component: string
  classification: Classification
  code_licence?: string | null
  weights_licence?: string | null
  output_terms?: string | null
  source_url?: string | null
  verified_on?: string | null
  conditions?: string[]
  notes?: string | null
}

export type LicenceSummary = {
  classification: Classification
  blocked: boolean
  conditions: string[]
  components: LicenceRecord[]
}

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

export type AssetSummary = {
  id: string
  name: string
  category: string
  engine: string
  brief: string
  tags: string[]
  /** What it is for: decides what validation warns about. */
  kind?: string
  target?: string
  tier?: string
  style?: string
  derived_from?: { asset: string; version: string; change: string }
  open_notes?: number
  created_at: string
  updated_at: string
  versions: string[]
  latest: string | null
  /** In a project folder: the newest packaged version, and what the game has. */
  packaged?: string | null
  published?: { version: string; files: string[]; missing: string[] } | null
  latest_version: {
    version: string
    status: VersionStatus
    interrupted?: boolean
    level: Level
    pipeline: string
    ended_at: string | null
    licence: Classification | null
    main_artifact: Artifact | null
    thumbnail: Artifact | null
  } | null
}

export type AssetDetail = AssetSummary & {
  dir: string
  publish_to?: string | null
  versions_detail: {
    version: string
    parent: string | null
    pipeline: string
    status: VersionStatus
    interrupted?: boolean
    level: Level
    created_at: string
    ended_at: string | null
    error: string | null
    exported?: boolean
  }[]
}

/** What the shared version panels read of a version's manifest. */
export type VersionManifest = {
  level: Level
  status: VersionStatus
  pipeline: string
  params: Record<string, unknown>
  artifacts: Record<string, Artifact>
  licence: LicenceSummary | null
  exported?: boolean
  started_at: string | null
  ended_at: string | null
  error: string | null
}
