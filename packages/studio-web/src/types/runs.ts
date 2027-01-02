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
