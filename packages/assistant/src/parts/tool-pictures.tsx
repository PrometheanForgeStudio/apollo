"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

/** The pictures a call returned, each opening large. */
export function ToolPictures({ pictures }: { pictures: string[] }) {
  const { t } = useTranslation("assistant")
  const [open, setOpen] = React.useState<number | null>(null)
  const name = (i: number) => t("tool.picture", { number: i + 1 })
  return (
    <>
      <div className="flex flex-wrap gap-2">
        {pictures.map((url, i) => (
          <button
            key={i}
            type="button"
            onClick={() => setOpen(i)}
            className="overflow-hidden rounded-lg border hover:border-primary/60"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={url} alt={name(i)} className="h-24 object-contain" />
          </button>
        ))}
      </div>
      <Dialog
        open={open !== null}
        onOpenChange={(next) => !next && setOpen(null)}
      >
        <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-5xl">
          {open !== null && (
            <>
              <DialogHeader>
                <DialogTitle>{name(open)}</DialogTitle>
              </DialogHeader>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={pictures[open]}
                alt={name(open)}
                className="mx-auto max-h-[75vh] rounded-lg object-contain"
              />
            </>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
