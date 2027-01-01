export type NoteState = "open" | "waiting" | "changed" | "done" | "declined"

export type Note = {
  id: string
  version: string
  text: string
  point: [number, number, number] | null
  status: "open" | "done" | "declined"
  state: NoteState
  changed_in: string | null
  screenshot?: boolean
  closeup?: boolean
  normal?: [number, number, number]
  object?: string
  material?: string
  node?: string
  local?: [number, number, number]
  camera?: {
    position: [number, number, number]
    target: [number, number, number]
  }
  created_at?: string
  replies: { by: string; text: string; at: string }[]
}

export type Approval = {
  stage_id: string
  when: "before" | "after"
  state: "pending" | "approved" | "rejected"
  note: string | null
  at: string | null
}

export type Gate = Approval & {
  asset: string
  asset_name: string
  version: string
}

/** What a pin placed on a model hit. */
export type NoteHit = Pick<
  Note,
  "normal" | "object" | "material" | "node" | "local" | "camera"
>

/** A note being written. `point` is set by clicking the model. */
export type Draft = {
  text: string
  point: [number, number, number] | null
  /** The view the pin was placed from, as a PNG data URL, and a close-up of the pin. */
  shot?: string
  close?: string
  /** What the pin hit. */
  hit?: NoteHit
}
