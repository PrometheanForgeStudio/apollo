"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { versionUrl } from "@workspace/studio-web/api"
import { Muted } from "@workspace/studio-web/ui"
import { facts, type Listing } from "./listing-facts"

/** What a waiting download is: read it before approving. */
export function MarketListing({
  asset,
  version,
  path,
  onLoaded,
}: {
  asset: string
  version: string
  path: string
  onLoaded?: () => void
}) {
  const { t } = useTranslation("studio")
  const [listing, setListing] = React.useState<Listing>()
  const loaded = React.useEffectEvent(() => onLoaded?.())
  React.useEffect(() => {
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? (r.json() as Promise<Listing>) : undefined))
      .catch(() => undefined)
      .then((data) => {
        if (cancelled || !data) return
        setListing(data)
        loaded()
      })
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  if (!listing) return <Muted>{t("market.loading")}</Muted>
  return (
    <div className="grid gap-1 rounded-lg bg-muted/40 p-3 text-sm">
      <a
        href={listing.url}
        target="_blank"
        rel="noreferrer"
        className="underline underline-offset-4"
      >
        {listing.name}
      </a>
      <span className="text-muted-foreground">{facts(listing, t)}</span>
      <Muted>{t("market.declared")}</Muted>
      {listing.source === "fab" ? (
        <a
          href="https://www.fab.com/eula"
          target="_blank"
          rel="noreferrer"
          className="underline underline-offset-4"
        >
          {t("market.fabEula")}
        </a>
      ) : null}
    </div>
  )
}
