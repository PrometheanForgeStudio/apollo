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
import { toast } from "@workspace/ui/components/toast"

import i18n from "@workspace/i18n"

export const failed = (
  error: unknown,
  title: string = i18n.t("studioWeb:failed")
) => toast.add({ type: "error", title, description: (error as Error).message })

export const done = (title: string, description?: string) =>
  toast.add({ type: "success", title, description })

export function PageTitle({
  title,
  description,
  children,
}: {
  title: React.ReactNode
  description?: React.ReactNode
  children?: React.ReactNode
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="flex min-w-0 flex-col gap-1">
        <h1 className="text-2xl font-bold">{title}</h1>
        {description ? (
          <p className="text-sm text-muted-foreground">{description}</p>
        ) : null}
      </div>
      {children ? (
        <div className="flex flex-wrap items-center gap-2">{children}</div>
      ) : null}
    </div>
  )
}

export function Problem({ error }: { error?: string }) {
  return error ? (
    <p role="alert" className="text-sm text-destructive">
      {error}
    </p>
  ) : null
}

export function Muted({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>
}

/** Asks before doing something that costs or destroys. `onConfirm` may throw: it is reported. */
export function Confirm({
  open,
  title,
  description,
  action,
  destructive = false,
  disabled = false,
  onConfirm,
  onClose,
  children,
}: {
  open: boolean
  title: string
  description: React.ReactNode
  action: string
  destructive?: boolean
  disabled?: boolean
  onConfirm: () => Promise<void>
  onClose: () => void
  children?: React.ReactNode
}) {
  const { t } = useTranslation("studioWeb")
  const [busy, setBusy] = React.useState(false)
  async function confirm() {
    setBusy(true)
    try {
      await onConfirm()
      onClose()
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog open={open} onOpenChange={(next) => !next && !busy && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        {children}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>
            {t("cancel", { ns: "common" })}
          </Button>
          <Button
            variant={destructive ? "destructive" : "default"}
            onClick={confirm}
            disabled={busy || disabled}
          >
            {busy ? <Spinner data-icon="inline-start" /> : null}
            {action}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export { Choice } from "@workspace/flow-editor/choice"
