import type { LicenceRecord } from "./licences"
import type { AssessmentLevel } from "./machine"
import type { Level } from "./versions"

export type ParamSpec = {
  name: string
  label: string
  kind: "text" | "number" | "choice" | "file" | "bool" | "textarea"
  default: string | number | boolean | null
  choices: string[] | null
  help: string
  required: boolean
  show_when: Record<string, string[]> | null
}

export type PipelineInfo = {
  id: string
  title: string
  category: string
  description: string
  params: ParamSpec[]
  main_artifact: string
}

export type PlanRow = {
  id: string
  title: string
  capability: string | null
  params?: Record<string, unknown>
  inputs?: Record<string, string>
  provider?: string
  provider_name?: string
  provider_version?: string | null
  assessment?: { level: AssessmentLevel; reasons: string[] }
  optional: boolean
  marks: Level | null
  skip_reason?: string
  usual_s?: number // how long this stage usually takes here, in a plan
  licences?: LicenceRecord[]
  remote?: boolean
  approval: "before" | "after" | null // this stage is a human approval gate
  approval_state?: "pending" | "approved" | "rejected" | null // resolved at plan/run time
}

export type Run = {
  id: string
  project: string
  title: string
  args: string[]
  command: string[]
  lane: "heavy" | "light"
  status: "queued" | "running" | "completed" | "failed" | "cancelled" | "lost"
  created_at: string
  started_at: string | null
  ended_at: string | null
  exit_code: number | null
  queue_position?: number
  progress?: {
    fraction: number | null
    label: string
    /** What a tool other than a pipeline says it has left. */
    remaining: string | null
    detail?: string | null
    /** A pipeline's estimate from earlier runs; null when there is none. */
    remaining_s?: number | null
    slow?: boolean
    /** remaining_s is only a floor: the tool's time for the part it is on. */
    at_least?: boolean
    until_approval?: boolean
  } | null
}

export type CliOption = {
  dest: string
  flag: string | null
  positional: boolean
  kind: "flag" | "list" | "choice" | "number" | "text"
  help: string | null
  default: unknown
  choices: (string | number)[] | null
  required: boolean
  nargs: number | string | null
  metavar: string | string[] | null
  integer: boolean
}
export type CliCommand = {
  name: string
  path: string[]
  help: string | null
  description: string | null
  options: CliOption[]
  commands: CliCommand[]
}
