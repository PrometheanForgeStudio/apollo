// What the patterns draw. They are shapes, not the server's types, so any app can feed them.

export type PlanStep = {
  id: string
  content: string
  status: "pending" | "in_progress" | "completed" | "cancelled" | "blocked"
}

export type Source = { url: string; title?: string | null }

/** A step a helper took. */
export type HelperStep = {
  name: string
  status?: "running" | "done" | "error" | null
}

export type Check = {
  label: string
  status: string
  severity: string
  message: string
}

export type Traceback = { error: string; frames: string[] }

export type TaskKind = "blender" | "look" | "change" | "page" | "other"

export type Effort = "auto" | "off" | "low" | "medium" | "high"

export type ModelRef = { provider_id: string; model: string }

export type ProviderModels = {
  provider_id: string
  provider_name: string
  models: { id: string; name?: string | null; tools?: boolean | null }[]
}
