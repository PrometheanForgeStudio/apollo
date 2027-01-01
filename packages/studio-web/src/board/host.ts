/** What the board asks of the app: a task's branch is the app's to make and to show. */
import type { Task } from "@workspace/studio-web/types/tasks"

export type BoardHost = {
  /** The task's branch and the chat on it, made if need be, with what to ask the agent. */
  start: (
    task: Task,
    brief: string,
    folder: string
  ) => Promise<{ chat: string; ask: string }>
  /** Where a task's branch is reviewed. */
  reviewHref: (build: string) => string
}
