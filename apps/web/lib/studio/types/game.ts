import type {
  Autopilot, CriterionCheck, Task } from "@workspace/studio-web/types/tasks"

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
    id:
      | "godot"
      | "unreal"
      | "unity"
      | "threejs"
      | "bevy"
      | "defold"
      | "ebitengine"
      | "love"
      | "pygame"
      | "roblox"
    version: string | null
  } | null
  brief: string
  tasks: Task[]
  /** Whether ready tasks start by themselves, and what keeps them from it. */
  autopilot?: Autopilot
  /** How the newest tests, export and played build ended. */
  last: Partial<Record<"tests" | "export" | "build", Result>>
}
