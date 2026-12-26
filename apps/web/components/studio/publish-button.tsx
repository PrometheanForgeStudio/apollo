"use client"

import * as React from "react"
import { CheckIcon, UploadIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Spinner } from "@workspace/ui/components/spinner"

import { studio } from "@/lib/studio/api"
import type { AssetSummary } from "@/lib/studio/types"
import { done, failed } from "./common"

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
          ? "Nothing packaged to publish yet"
          : published
            ? `The game has ${published.version}`
            : "Not in the game yet"
      }
      onClick={async () => {
        setBusy(true)
        try {
          const found = await studio<{ folder: string }>(
            `/assets/${asset}/publish`,
            { method: "POST", body: { version } }
          )
          done(`Published ${version}`, found.folder)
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
      {current ? `Published ${version}` : `Publish ${version ?? ""}`}
    </Button>
  )
}
