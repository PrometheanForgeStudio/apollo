"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { useStudio, versionUrl } from "@workspace/studio-web/api"
import type { Note, VersionRecord } from "@/lib/studio/types"

/** The version made for a note, seen from where the note was written. */
export function AfterShot({
  asset,
  note,
  version,
}: {
  asset: string
  note: Note
  version: string
}) {
  const { t } = useTranslation("studio")
  const { data } = useStudio<VersionRecord>(
    `/assets/${asset}/versions/${version}`
  )
  const main = data?.main_artifact
    ? data.artifacts[data.main_artifact]
    : undefined
  const url =
    main?.kind === "mesh.glb"
      ? versionUrl(asset, version, main.path)
      : undefined
  const [image, setImage] = React.useState<string>()
  const [asked, setAsked] = React.useState(false)
  React.useEffect(() => {
    if (!asked || !url) return
    let cancelled = false
    void import("@workspace/viewer/three-view")
      .then((m) => m.renderShot(url, note.camera, note.point))
      .then((shot) => !cancelled && setImage(shot))
      .catch(() => !cancelled && setImage(""))
    return () => {
      cancelled = true
    }
    // The note's camera and point never change once written.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asked, url])
  if (!url) return null
  return image ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={image}
      alt={t("changeNotes.afterAlt", { version, note: note.id })}
      className="max-h-32 w-fit rounded-md"
    />
  ) : (
    <Button
      size="xs"
      variant="outline"
      className="w-fit"
      disabled={asked && image === undefined}
      onClick={() => {
        setImage(undefined)
        setAsked(true)
      }}
    >
      {asked && image === undefined
        ? t("changeNotes.drawing")
        : t("changeNotes.showFrom", { version })}
    </Button>
  )
}
