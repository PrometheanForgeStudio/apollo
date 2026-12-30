"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Spinner } from "@workspace/ui/components/spinner"

/** A save was refused: the person says which of the two graphs stays. */
export function SaveConflict({
  open,
  onClose,
  onReload,
  onOverwrite,
}: {
  open: boolean
  onClose: () => void
  onReload: () => Promise<void>
  onOverwrite: () => Promise<void>
}) {
  const { t } = useTranslation("studio")
  const [busy, setBusy] = React.useState(false)
  async function choose(choice: () => Promise<void>) {
    setBusy(true)
    try {
      await choice()
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog open={open} onOpenChange={(next) => !next && !busy && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("workflows.conflictTitle")}</DialogTitle>
          <DialogDescription>
            {t("workflows.conflictDescription")}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>
            {t("cancel", { ns: "common" })}
          </Button>
          <Button
            variant="outline"
            onClick={() => choose(onReload)}
            disabled={busy}
          >
            {t("workflows.loadSaved")}
          </Button>
          <Button
            variant="destructive"
            onClick={() => choose(onOverwrite)}
            disabled={busy}
          >
            {busy ? <Spinner data-icon="inline-start" /> : null}
            {t("workflows.overwriteSaved")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
