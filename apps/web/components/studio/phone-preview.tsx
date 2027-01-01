"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { SmartphoneIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { studio } from "@workspace/studio-web/api"
import { Muted, failed } from "@workspace/studio-web/ui"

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
  const { t } = useTranslation("studio")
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
        <SmartphoneIcon data-icon="inline-start" /> {t("phonePreview.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={(next) => (next ? share() : close())}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t("phonePreview.title")}</DialogTitle>
            <DialogDescription>
              {t("phonePreview.description")}
            </DialogDescription>
          </DialogHeader>
          {link ? (
            <div className="grid justify-items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element -- an SVG made here */}
              <img
                src={`data:image/svg+xml,${encodeURIComponent(link.qr)}`}
                alt={t("phonePreview.qrAlt")}
                className="size-64 rounded-md"
              />
              <span className="font-mono text-xs break-all">{link.url}</span>
              <Muted>
                {link.ios
                  ? t("phonePreview.allPhones")
                  : t("phonePreview.androidOnly")}{" "}
                {t("phonePreview.sameNetwork")}
              </Muted>
              {link.finishes?.length ? (
                <Muted>
                  {t("phonePreview.finishes", {
                    finishes: link.finishes.join(", "),
                  })}
                </Muted>
              ) : null}
            </div>
          ) : (
            <Muted>{t("phonePreview.preparing")}</Muted>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
