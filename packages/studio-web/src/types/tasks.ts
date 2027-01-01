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

/** Whether ready tasks start by themselves, and what keeps them from it. */
export type Autopilot = { on: boolean; problem: string }

/** What `/board` answers: the open project's tasks and what the board needs around them. */
export type BoardData = {
  /** Null when no folder is open. */
  folder: string | null
  brief: string
  tasks: Task[]
  autopilot?: Autopilot
}
