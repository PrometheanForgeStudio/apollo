import type { CollisionDetection } from "@dnd-kit/core"
import { pointerWithin, rectIntersection } from "@dnd-kit/core"

import type { Priority, Task } from "@workspace/studio-web/types/tasks"

export const COLUMNS = [
  "backlog",
  "progress",
  "agent",
  "review",
  "done",
] as const
export type Column = (typeof COLUMNS)[number]
export const PRIORITIES: Priority[] = ["low", "medium", "high"]

/** Where a task shows. Only todo, doing and done are stored; the rest is its agent's doing. */
export function columnOf(task: Task): Column {
  if (task.status === "done") return "done"
  const state = task.agent?.state
  if (state === "running" || state === "waiting") return "agent"
  if (state) return "review"
  return task.status === "doing" ? "progress" : "backlog"
}

/** Why a task can't be dropped on a column, or null when it can. */
export function refusal(task: Task, to: Column) {
  const state = task.agent?.state
  if (to === "review") return "review" as const
  if (state === "running" || state === "waiting") return "running" as const
  if (to === "done")
    return task.build
      ? ("merge" as const)
      : task.waits_for.length
        ? ("waits" as const)
        : null
  if (to === "backlog") return task.build ? ("branch" as const) : null
  if (task.waits_for.length && !task.build) return "waits" as const
  if (state) return "replied" as const
  if (to === "agent" && task.blocked) return "blocked" as const
  return null
}

/** The column under the pointer; with the keyboard, the one the card is over. */
export const under: CollisionDetection = (args) =>
  args.pointerCoordinates ? pointerWithin(args) : rectIntersection(args)

/** Higher first; equal ones keep the list's order, as the autopilot takes them. */
export const rank = (task: Task) =>
  task.priority ? PRIORITIES.indexOf(task.priority) : -1
