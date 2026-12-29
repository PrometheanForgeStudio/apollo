import type { Classification } from "./licences"
import type { Artifact, Level, VersionStatus } from "./versions"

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
