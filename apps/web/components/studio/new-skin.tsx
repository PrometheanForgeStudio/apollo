"use client"

import * as React from "react"
import { PaletteIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"

import { studio } from "@/lib/studio/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import { failed } from "./common"

/** Whether this version kept the shape a new skin is painted on. */
export const canSkin = (v: VersionRecord) => Boolean(v.artifacts["source:shape"] && v.artifacts["source:input"] && v.artifacts["process:mesh"])

export function NewSkin({ asset, record, onStarted }: { asset: string; record: VersionRecord; onStarted: (run: string) => void }) {
  const [open, setOpen] = React.useState(false)
  const [text, setText] = React.useState("")
  const [busy, setBusy] = React.useState(false)

  async function run() {
    setBusy(true)
    try {
      const started = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline === "prop-3d-from-brief" ? "prop-3d" : record.pipeline,
          from_version: record.version,
          params: { skin_version: record.version, skin: text },
        },
      })
      setOpen(false)
      onStarted(started.id)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <PaletteIcon data-icon="inline-start" /> New skin
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>New skin for {record.version}</DialogTitle>
            <DialogDescription>
              Change colours and materials. The shape, rig and motions stay the same. You approve each new picture before
              the model is painted; if it is not what you wanted, reject it and ask again.
            </DialogDescription>
          </DialogHeader>
          <Input value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="What to change" placeholder="What to change, e.g. make the boots white" />
          <Button className="w-fit" onClick={run} disabled={!text.trim() || busy}>
            Draw the new picture
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
