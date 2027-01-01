"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Muted } from "@workspace/studio-web/ui"
import { GlbView } from "@workspace/studio-web/files/file-preview"
import { versionUrl } from "@workspace/studio-web/api"
import { keepFresh } from "@workspace/studio-web/live"

/** The model as a running change script last showed it (`common.live()`). Nothing until it does. */
export function LiveModel({
  asset,
  version,
}: {
  asset: string
  version: string
}) {
  const { t } = useTranslation("studio")
  const url = versionUrl(asset, version, "stages/change/live.glb")
  const [at, setAt] = React.useState("")

  React.useEffect(() => {
    let stopped = false
    const look = () =>
      // One byte: only to learn whether the file is there and when it was written.
      fetch(url, { cache: "no-store", headers: { Range: "bytes=0-0" } })
        .then(
          (r) => !stopped && r.ok && setAt(r.headers.get("last-modified") ?? "")
        )
        .catch(() => {})
    const stop = keepFresh(look, 2000, [`asset:${asset}`])
    return () => {
      stopped = true
      stop()
    }
  }, [url, asset])

  if (!at) return null
  return (
    <div className="grid gap-1">
      <Muted>{t("liveModel.building")}</Muted>
      <GlbView src={`${url}&at=${encodeURIComponent(at)}`} className="h-80" />
    </div>
  )
}
