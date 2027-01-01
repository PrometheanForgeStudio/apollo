"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { versionUrl } from "@workspace/studio-web/api"

/** The script a change is about to run, shown where it is approved. */
export function ChangeScript({
  asset,
  version,
  path,
  textures,
}: {
  asset: string
  version: string
  path: string
  /** Poly Haven "id:1k,…" the run downloads once approved. */
  textures: string
}) {
  const { t } = useTranslation("studio")
  const [script, setScript] = React.useState<string>()
  React.useEffect(() => {
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.statusText))))
      .then((text) => !cancelled && setScript(text))
      .catch(() => !cancelled && setScript(undefined))
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  return (
    <div className="grid min-w-0 gap-1.5">
      <p className="text-sm text-destructive">{t("changeNotes.readFirst")}</p>
      {textures ? (
        <p className="text-sm">
          {t("changeNotes.alsoDownloads")}{" "}
          <span className="font-mono">{textures}</span>
        </p>
      ) : null}
      <pre className="max-h-96 overflow-auto rounded-lg bg-muted/40 p-2 text-xs">
        {script ?? t("changeNotes.loadingScript")}
      </pre>
    </div>
  )
}
