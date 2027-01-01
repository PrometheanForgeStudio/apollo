"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { CheckIcon, UploadIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Spinner } from "@workspace/ui/components/spinner"

import { studio } from "@workspace/studio-web/api"
import type { AssetSummary } from "@/lib/studio/types"
import { done, failed } from "@workspace/studio-web/ui"

/** One click puts a packaged version into the game. It says when the game already has it. */
export function PublishButton({
  asset,
  version,
  published,
  onPublished,
}: {
  asset: string
  /** Null when there is nothing packaged to publish. */
  version: string | null
  published: AssetSummary["published"]
  onPublished: () => void
}) {
  const { t } = useTranslation("studio")
  const [busy, setBusy] = React.useState(false)
  const current =
    !!version && published?.version === version && !published.missing.length
  return (
    <Button
      size="sm"
      variant={current || !version ? "outline" : "default"}
      disabled={busy || !version}
      title={
        !version
          ? t("publishButton.nothing")
          : published
            ? t("publishButton.gameHas", { version: published.version })
            : t("publishButton.notInGame")
      }
      onClick={async () => {
        setBusy(true)
        try {
          const found = await studio<{ folder: string }>(
            `/assets/${asset}/publish`,
            { method: "POST", body: { version } }
          )
          done(t("publishButton.published", { version }), found.folder)
          onPublished()
        } catch (e) {
          failed(e)
        } finally {
          setBusy(false)
        }
      }}
    >
      {busy ? (
        <Spinner data-icon="inline-start" />
      ) : current ? (
        <CheckIcon data-icon="inline-start" />
      ) : (
        <UploadIcon data-icon="inline-start" />
      )}
      {current
        ? t("publishButton.published", { version })
        : t("publishButton.publish", { version: version ?? "" })}
    </Button>
  )
}
