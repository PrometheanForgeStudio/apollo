"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"

import { studio } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"
import { Confirm, done } from "@workspace/studio-web/ui"
import { MarketListing } from "./market/listing"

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
  const { t } = useTranslation("studio")
  const [note, setNote] = React.useState("")
  const [shown, setShown] = React.useState<string>()
  // Approving a download accepts the model's licence, so it is read here first.
  const download = gate?.approve && gate.stage === "download" ? gate : null
  const key = download ? `${download.asset}/${download.version}` : ""
  const close = () => {
    setNote("")
    setShown(undefined)
    onClose()
  }
  return (
    <Confirm
      open={!!gate}
      title={
        gate
          ? t(gate.approve ? "gates.approveTitle" : "gates.rejectTitle", {
              stage: gate.stage,
            })
          : ""
      }
      description={
        gate
          ? t(
              gate.approve
                ? "gates.approveDescription"
                : "gates.rejectDescription",
              { asset: gate.asset, version: gate.version }
            )
          : ""
      }
      action={t(
        download
          ? "gates.acceptAndApprove"
          : gate?.approve
            ? "gates.approve"
            : "gates.reject"
      )}
      disabled={!!download && shown !== key}
      destructive={!gate?.approve}
      onClose={close}
      onConfirm={async () => {
        if (!gate) return
        const { run } = await studio<{ run?: Run | null }>(
          `/assets/${gate.asset}/decide`,
          {
            method: "POST",
            body: {
              version: gate.version,
              stage: gate.stage,
              approve: gate.approve,
              note,
            },
          }
        )
        done(
          t(gate.approve ? "gates.approved" : "gates.rejected", {
            stage: gate.stage,
          }),
          run ? t("gates.continues") : undefined
        )
        onDecided(run ?? null)
      }}
    >
      {download ? (
        <>
          <MarketListing
            key={key}
            asset={download.asset}
            version={download.version}
            path="stages/listing/listing.json"
            onLoaded={() => setShown(key)}
          />
          <p className="text-sm">{t("gates.accepts")}</p>
        </>
      ) : null}
      <div className="grid gap-1.5">
        <Label htmlFor="decision-note">{t("gates.note")}</Label>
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
  const { t } = useTranslation("studio")
  return (
    <div className="flex gap-2">
      <Button size="sm" onClick={() => onDecide(true)}>
        {t("gates.approve")}
      </Button>
      <Button size="sm" variant="destructive" onClick={() => onDecide(false)}>
        {t("gates.reject")}
      </Button>
    </div>
  )
}
