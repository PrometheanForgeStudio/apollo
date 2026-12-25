"use client"

import * as React from "react"

import { Button } from "@workspace/ui/components/button"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"

import { studio } from "@/lib/studio/api"
import type { Run } from "@/lib/studio/types"
import { Confirm, done } from "./common"

export type Deciding = {
  asset: string
  version: string
  stage: string
  approve: boolean
}

/** Records a person's decision at an approval gate, with an optional note. */
export function DecideDialog({
  gate,
  onClose,
  onDecided,
}: {
  gate: Deciding | null
  onClose: () => void
  /** `run` is the resumed run, when this was the last decision it waited for. */
  onDecided: (run: Run | null) => void
}) {
  const [note, setNote] = React.useState("")
  const close = () => {
    setNote("")
    onClose()
  }
  return (
    <Confirm
      open={!!gate}
      title={
        gate ? `${gate.approve ? "Approve" : "Reject"} ${gate.stage}?` : ""
      }
      description={
        gate
          ? `${gate.asset} ${gate.version}. ${gate.approve ? "The run continues once nothing else waits for a decision." : "The version stops at this stage for good; start a new version to try again."}`
          : ""
      }
      action={gate?.approve ? "Approve" : "Reject"}
      destructive={!gate?.approve}
      onClose={close}
      onConfirm={async () => {
        if (!gate) return
        const { run } = await studio<{ run?: Run | null }>(`/assets/${gate.asset}/decide`, {
          method: "POST",
          body: {
            version: gate.version,
            stage: gate.stage,
            approve: gate.approve,
            note,
          },
        })
        done(
          `${gate.stage} ${gate.approve ? "approved" : "rejected"}`,
          run ? "The run continues." : undefined
        )
        onDecided(run ?? null)
      }}
    >
      <div className="grid gap-1.5">
        <Label htmlFor="decision-note">Note (optional)</Label>
        <Textarea
          id="decision-note"
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </div>
    </Confirm>
  )
}

export function DecideButtons({
  onDecide,
}: {
  onDecide: (approve: boolean) => void
}) {
  return (
    <div className="flex gap-2">
      <Button size="sm" onClick={() => onDecide(true)}>
        Approve
      </Button>
      <Button size="sm" variant="destructive" onClick={() => onDecide(false)}>
        Reject
      </Button>
    </div>
  )
}
