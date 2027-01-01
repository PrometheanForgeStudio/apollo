import type { PlanRow } from "@/lib/studio/types"

// What the apollo-assets skill can make, so what the assistant is offered for.
export const MODEL_CATEGORIES = ["prop", "environment", "character"]

export type Template = {
  id: string
  category: string
  title: string
  description: string
  /** Changes a version the asset already has, so a new asset has no use for it. */
  needs_version: boolean
}
export type Saved = { id: string; label: string; nodes: number }
export type Choosing = { template: Template } | { saved: Saved } | "assistant"
export type Plan = { ok: boolean; plan?: PlanRow[]; error?: string }
