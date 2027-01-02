import type { LicenceRecord } from "@workspace/studio-web/types/assets"

export type AssessmentLevel =
  | "suitable"
  | "reduced"
  | "not-installed"
  | "other-machine"
  | "external"
  | "unsupported"

export type Hardware = {
  os: string
  os_version: string
  arch: string
  cpu: string
  cpu_count: number
  memory_gb: number | null
  unified_memory: boolean
  disk_free_gb: number | null
  python: string
  accelerators: {
    kind: string
    name: string
    memory_gb: number | null
    source: string
  }[]
  accelerator_kinds: string[]
  gpu_memory_gb: number | null
  notes: string[]
}

export type Component = {
  terms: string
  agreed: string
  id: string
  name: string
  kind: "model" | "tool" | "python"
  purpose: string
  licence: string
  source: string
  size_gb: number | null
  installed: boolean
  location: string
  used_gb: number | null
  needs: string[]
  missing: string
  installable: boolean
  removable: boolean
  hint: string
  command: string
}

export type Provider = {
  id: string
  name: string
  kind: string
  homepage: string
  remote: boolean
  installable: boolean
  install_hint: string
  capabilities: {
    id: string
    summary: string
    inputs: Record<string, string>
    outputs: Record<string, string>
  }[]
  requirements: {
    os: string[]
    accelerators: string[]
    min_memory_gb: number | null
    recommended_memory_gb: number | null
    min_gpu_memory_gb: number | null
    disk_gb: number | null
    network: boolean
    uploads_user_data: boolean
    cost: string
    evidence: string | null
  }
  licences: LicenceRecord[]
  status: {
    installed: boolean
    version: string | null
    location: string | null
    missing: string[]
    message: string
  }
  assessment: { level: AssessmentLevel; reasons: string[] }
}

export type Integration = {
  id: string
  name: string
  role: string
  state: "running" | "installed" | "missing" | "unknown"
  detail: string
  url?: string | null
  start?: string | null
}
