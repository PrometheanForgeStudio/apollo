import type { Task } from "@workspace/studio-web/types/tasks"

export type Change = (body: Partial<Task>) => Promise<boolean>
