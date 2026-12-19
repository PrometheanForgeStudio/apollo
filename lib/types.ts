/** Shapes shared by the server and the browser. */

import type { Lane } from "./lanes";
import type { Progress } from "./progress";

export type JobKind = "tool" | "agent";
export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled" | "lost";

/** What to start when a job ends well. */
export type FollowUp =
  | { type: "tool"; args: string[]; then?: FollowUp[] }
  | {
      type: "agent";
      runner: string;
      role: string;
      model: string;
      mode: string;
      prompt?: string;
      /** Use the reviewer prompt of this model's newest build (written by `model review`). */
      reviewOf?: string;
    };

export interface Job {
  id: string;
  kind: JobKind;
  title: string;
  /** The exact program and arguments that run. */
  argv: string[];
  /** For tools: the command path, e.g. ["asset", "prop"]. */
  command?: string[];
  /** For tools: the arguments after `python -m tools`. */
  args?: string[];
  /** The agent conversation this job belongs to: its turn, or a run it started. */
  threadId?: string;
  /** Heavy jobs run one at a time. */
  lane: Lane;
  createdAt: string;
  startedAt?: string;
  endedAt?: string;
  pid?: number;
  status: JobStatus;
  exitCode?: number | null;
  /** Started after this job ended well. */
  then?: FollowUp[];
  /** The jobs or conversations its follow-ups started. */
  next?: { jobId?: string; threadId?: string; title: string }[];
  /** The job that started this one. */
  parentId?: string;
  progress?: Progress | null;
  /** Place in the heavy queue, from 1. */
  queuePosition?: number;
}

export interface OutputFile {
  path: string;
  size: number;
  mtime: string;
}

export interface JobOutputs {
  files: OutputFile[];
  /** recorded: the command listed what it wrote. scan: files changed while it ran (a guess). */
  method: "recorded" | "scan";
}

export interface CliOption {
  dest: string;
  flag: string | null;
  positional: boolean;
  kind: "flag" | "list" | "choice" | "number" | "text";
  help: string | null;
  default: unknown;
  choices: (string | number)[] | null;
  required: boolean;
  nargs: number | string | null;
  metavar: string | string[] | null;
  integer: boolean;
}

export interface CliCommand {
  name: string;
  path: string[];
  help: string | null;
  description: string | null;
  options: CliOption[];
  commands: CliCommand[];
}

/** Values typed into a command form: text for text and numbers, booleans for flags. */
export type FormValues = Record<string, string | boolean>;

export interface Thread {
  id: string;
  title: string;
  /** Which agent program: claude, opencode, omp or hermes. */
  runner: string;
  role: string;
  /** Empty: the program's own default model. */
  model: string;
  /** One of the runner's permission modes. */
  mode: string;
  /** The runner's own session id, once known. */
  sessionId: string | null;
  createdAt: string;
  turns: { jobId: string; prompt: string }[];
  /** Files shown, questions asked and permissions requested by the agent. */
  events?: ThreadEvent[];
  /** Conversations started together on the same brief, to compare agents. */
  groupId?: string;
}

export interface ThreadEvent {
  id: string;
  type: "show" | "ask" | "permission" | "progress" | "error" | "tool_result";
  /** The turn it happened in. */
  jobId?: string;
  at: string;
  /** The note, the question, or the tool asking permission. */
  text: string;
  paths?: string[];
  options?: string[];
  /** For permission: the tool's input. */
  input?: unknown;
  answer?: { text: string; allow?: boolean; at: string };
  /** The answer was sent to the agent as its next message. */
  delivered?: boolean;
  /** For progress events: completion percentage. */
  progress?: number;
  /** For progress events: current step description. */
  step?: string;
  /** For error events: error details. */
  error?: string;
  /** For tool_result: the tool's output. */
  result?: string;
  /** For tool_result: whether the tool succeeded. */
  success?: boolean;
  /** Cost in USD for this event/turn. */
  costUsd?: number;
  /** Duration in seconds for this event/turn. */
  durationSec?: number;
}

export interface ModelSummary {
  name: string;
  type: string;
  brief: string;
  height: number | null;
  approved: { file: string; date: string; round: string; evidence: string } | null;
  rounds: string[];
  refs: string[];
  thumbnail: string | null;
}

export interface ModelRound {
  name: string;
  sheets: string[];
  models: string[];
  logs: string[];
  reviewerPrompt: string | null;
}

/** Detailed round info for history tab: includes computed stats and diff vs previous round. */
export interface ModelRoundDetail {
  name: string;
  date: string;
  sheets: string[];
  models: string[];
  logs: string[];
  reviewerPrompt: string | null;
  /** Computed from the GLB in this round */
  stats: {
    triangles: number;
    materials: number;
    textureSizes: Record<string, number>; // material slot -> max dimension
    bounds: { x: number; y: number; z: number }; // size in meters
    vertexColors: boolean;
    uvOverlaps: number;
  } | null;
  /** Diff vs previous round (null for first round) */
  diff: {
    triangles: number;
    trianglesPct: number;
    materials: number;
    bounds: { x: number; y: number; z: number };
    textureSizes: Record<string, number>;
  } | null;
  /** Whether this round was approved */
  approved: boolean;
  /** Approval evidence if approved */
  evidence: string | null;
}
