import type { Node } from "@xyflow/react"

import type { Approval, PlanRow, StageState } from "@/lib/studio/types"
import type { Kind } from "./kinds"

export type Port = { name: string; kind: Kind; wired: boolean }

export type Actions = {
  /** Make this stage again, with what feeds it, and stop there. */
  onAgain: (stageId: string) => void
  /** Run what leads to this stage, and it, reusing what can be. */
  onUntil: (stageId: string) => void
  /** Don't reuse what this stage made so far. */
  onForget: (stageId: string) => void
}

export type Picture = { name: string; path: string }

export type Gates = {
  /** Where a file of the version is. */
  src: (path: string) => string
  onOpen: (path: string) => void
  onDecide: (stageId: string, approve: boolean) => void
  /** Show the Stages tab, for a gate that has to be read first. */
  onRead: () => void
}

export type StageNode = Node<
  {
    row: PlanRow
    state?: StageState
    gate?: Approval
    inputs: Port[]
    outputs: Port[]
    /** Set while the stage waits for a person. */
    waiting?: Gates
    /** The sounds the stage made, to hear on its card. */
    sounds?: { path: string; url: string }[]
    /** What the card draws: what was made, or what a waiting gate decides on. */
    shown?: Gates & { pictures: Picture[] }
    actions?: Actions
  },
  "stage"
>
