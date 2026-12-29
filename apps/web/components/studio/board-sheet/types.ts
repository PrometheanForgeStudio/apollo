import type { Task } from "@/lib/studio/types"

export type Change = (body: Partial<Task>) => Promise<boolean>
