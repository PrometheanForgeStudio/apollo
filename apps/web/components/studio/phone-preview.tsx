"use client"

import * as React from "react"
import { SmartphoneIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { studio } from "@/lib/studio/api"
import { Muted, failed } from "./common"

type Link = {
  url: string
  qr: string
  ios: boolean
  android: boolean
  finishes?: string[]
}

/** A QR code to see this version in AR on a phone. The port closes when the dialog does. */
export function PhonePreview({
  asset,
  version,
}: {
  asset: string
  version: string
}) {
  const [open, setOpen] = React.useState(false)
  const [link, setLink] = React.useState<Link>()

  async function share() {
    setOpen(true)
    setLink(undefined)
    try {
      setLink(
        await studio<Link>(`/assets/${asset}/versions/${version}/phone`, {
          method: "POST",
        })
      )
    } catch (e) {
      failed(e)
      setOpen(false)
    }
  }

  function close() {
    setOpen(false)
    studio("/phone", { method: "DELETE" }).catch(failed)
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={share}>
        <SmartphoneIcon data-icon="inline-start" /> View on a phone
      </Button>
      <Dialog open={open} onOpenChange={(next) => (next ? share() : close())}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>View in AR on a phone</DialogTitle>
            <DialogDescription>
              While this is open, anyone on your network who has the address can
              see this model. It closes with this window, or after 15 minutes.
            </DialogDescription>
          </DialogHeader>
          {link ? (
            <div className="grid justify-items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element -- an SVG made here */}
              <img
                src={`data:image/svg+xml,${encodeURIComponent(link.qr)}`}
                alt="QR code to the model"
                className="size-64 rounded-md"
              />
              <span className="font-mono text-xs break-all">{link.url}</span>
              <Muted>
                {link.ios ? "iPhone, iPad and Android." : "Android only."} The
                phone must be on the same network.
              </Muted>
              {link.finishes?.length ? (
                <Muted>
                  Pick a finish on the phone: {link.finishes.join(", ")}.
                </Muted>
              ) : null}
            </div>
          ) : (
            <Muted>Preparing the files…</Muted>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
