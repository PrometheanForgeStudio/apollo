"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { cn } from "@workspace/ui/lib/utils"

export type Action = { label: string; key?: string; run: () => void }

function List({
  actions,
  onClose,
}: {
  actions: Action[]
  onClose: () => void
}) {
  const { t } = useTranslation("viewer")
  const [words, setWords] = React.useState("")
  const [at, setAt] = React.useState(0)
  const found = actions.filter((a) =>
    words
      .toLowerCase()
      .split(/\s+/)
      .every((w) => a.label.toLowerCase().includes(w))
  )
  const run = (action: Action | undefined) => {
    if (!action) return
    onClose()
    action.run()
  }
  return (
    <div className="grid gap-2">
      <Input
        autoFocus
        value={words}
        placeholder={t("palette.placeholder")}
        aria-label={t("palette.input")}
        onChange={(e) => {
          setWords(e.target.value)
          setAt(0)
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault()
            run(found[at])
          }
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault()
            const by = e.key === "ArrowDown" ? 1 : -1
            setAt((at + by + found.length) % Math.max(found.length, 1))
          }
        }}
      />
      <div className="max-h-72 overflow-auto">
        {found.map((action, i) => (
          <button
            key={action.label}
            type="button"
            ref={
              i === at ? (el) => el?.scrollIntoView({ block: "nearest" }) : null
            }
            onClick={() => run(action)}
            className={cn(
              "flex w-full justify-between gap-4 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted",
              i === at && "bg-muted"
            )}
          >
            <span>{action.label}</span>
            {action.key ? (
              <kbd className="font-mono text-xs text-muted-foreground">
                {action.key === " " ? t("space") : action.key}
              </kbd>
            ) : null}
          </button>
        ))}
        {found.length ? null : (
          <p className="p-2 text-sm text-muted-foreground">
            {t("palette.empty")}
          </p>
        )}
      </div>
    </div>
  )
}

export function CommandPalette({
  open,
  onClose,
  actions,
}: {
  open: boolean
  onClose: () => void
  actions: Action[]
}) {
  const { t } = useTranslation("viewer")
  return (
    <Dialog open={open} onOpenChange={(next: boolean) => !next && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("commands")}</DialogTitle>
        </DialogHeader>
        {open ? <List actions={actions} onClose={onClose} /> : null}
      </DialogContent>
    </Dialog>
  )
}
