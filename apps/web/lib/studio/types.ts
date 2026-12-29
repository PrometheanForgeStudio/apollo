/** Shapes returned by `python -m tools hardware|provider|pipeline|asset ... --json` (backend/tools/core). */

export type Level =
  | "draft"
  | "generated"
  | "processed"
  | "validated"
  | "engine-verified"
  | "exported"
export type Classification =
  | "not-applicable"
  | "commercial-clear"
  | "conditional"
  | "unknown"
  | "non-commercial"
  | "territory-restricted"
export type AssessmentLevel =
  | "suitable"
  | "reduced"
  | "not-installed"
  | "other-machine"
  | "external"
  | "unsupported"
export type VersionStatus =
  | "planned"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "interrupted"
  | "awaiting-approval"
  | "rejected"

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

export type Gate = Approval & {
  asset: string
  asset_name: string
  version: string
}

export type Project = {
  name: string
  title: string
  folder: string | null
  repo_root: string | null
  exists: boolean
  library: string
  assets_dir: string | null
}
export type Folders = {
  path: string
  parent: string | null
  is_project: boolean
  folders: { name: string; path: string }[]
}
export type Projects = { active: string; projects: Project[] }

export type FileEntry = {
  name: string
  path: string
  kind: string
  size: number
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

export type Integration = {
  id: string
  name: string
  role: string
  state: "running" | "installed" | "missing" | "unknown"
  detail: string
  url?: string | null
  start?: string | null
}

export type CriterionCheck = {
  /** What a test names the criterion by. */
  key: string
  criterion: string
  state: "passed" | "failed" | "unchecked"
}

/** What the agent on a task's branch is doing, from its chat. */
export type TaskAgent = {
  conversation_id: string
  state: "running" | "waiting" | "failed" | "replied"
  /** Steps of the agent's own plan, when it made one. */
  done: number
  total: number
  step: string
  tool: string
}

export type Priority = "low" | "medium" | "high"

export type Task = {
  /** What to build and how to tell it works. */
  detail?: string
  /** What has to be true for the task to count as working. */
  criteria?: string[]
  id: string
  title: string
  status: "todo" | "doing" | "done"
  created_at: string
  /** The open branch for this task, if any. */
  build?: string | null
  /** Who on the team does it. */
  role?: string
  depends_on?: string[]
  /** Of those, the ones not done yet. */
  waits_for: string[]
  /** Its branch failed its tests too often: agents wait for the person. */
  blocked: boolean
  /** Where it is, when it started by itself. */
  auto?: {
    stage: "building" | "reviewing" | "ready" | "stopped"
    /** How many reviews it has had. */
    round: number | ""
    /** Its agent needs the person: an approval or a question. */
    waiting: boolean
    reason:
      | ""
      | "no_changes"
      | "tests_blocked"
      | "stopped_by_you"
      | "interrupted"
      | "reply_failed"
      | "no_verdict"
      | "reviewer_changed"
      | "rounds"
      | "discarded"
    /** What the reviewer said, or the error. */
    detail: string
  } | null
  /** Pinned on pictures of the running game. */
  notes?: { shot: string; x: number; y: number; text: string }[]
  priority?: Priority | ""
  /** A person's name, when it isn't only an agent's work. */
  assignee?: string
  subtasks?: { title: string; done: boolean }[]
  /** Ids of the assets it is about. */
  assets?: string[]
  /** Null until an agent was asked to work on it. */
  agent?: TaskAgent | null
}

export type TeamRole = {
  name: string
  title: string
  description: string
  /** Plans the work; specialists do it. */
  lead: boolean
  /** From the game's own apollo/team folder. */
  own: boolean
}

export type DesignPages = {
  folder: string | null
  pages: { name: string; title: string; size: number }[]
  suggested: { name: string; title: string; about: string }[]
}

/** Which code a run used. */
export type Code = { commit: string; tree: string; uncommitted: boolean }

export type Result = {
  exit_code: number
  at: string
  build: string | null
  code?: Code | null
  /** Whether the folder still holds that code; null when it can't be told. */
  current: boolean | null
}

export type PlayState = {
  run: {
    kind:
      "game" | "build" | "tests" | "simulate" | "script" | "export" | "install"
    build: string | null
    running: boolean
    exit_code: number | null
    /** Where an export left its file. */
    output: string | null
    code: Code | null
  } | null
  log: string
  errors: number
  /** Something is running, maybe in another project. */
  busy: boolean
  has_tests: boolean
  has_simulation: boolean
  /** Whether agents may run this game without asking. */
  unattended: boolean
  /** A web game whose packages aren't there yet. */
  needs_install: boolean
  /** The export presets of what is shown. */
  presets: { name: string; platform: string; file: string }[]
}

export type Build = {
  role: string
  failed_tests: number
  /** What the last failed test run printed, when agents are stopped. */
  blocked?: string | null
  id: string
  task_id: string
  title: string
  branch: string
  base_branch: string
  status: "open" | "merged" | "discarded"
  files: { status: string; path: string }[]
  diff: string
  truncated: boolean
  /** Names exactly the change shown; merging sends it back. */
  version: string
  conversation_id: string | null
  criteria: string[]
  /** The criteria, with what the tests said of each about the code shown here. */
  checks: CriterionCheck[]
  /** The newest tests that ran on this branch. */
  tests?: Result | null
}

export type Overview = {
  /** Null when no folder is open. */
  folder: string | null
  engine: {
    id: "godot" | "unreal" | "unity" | "threejs"
    version: string | null
  } | null
  brief: string
  tasks: Task[]
  /** Whether ready tasks start by themselves, and what keeps them from it. */
  autopilot?: { on: boolean; problem: string }
  /** How the newest tests, export and played build ended. */
  last: Partial<Record<"tests" | "export" | "build", Result>>
}
