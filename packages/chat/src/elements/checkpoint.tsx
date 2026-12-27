"use client"

import { useTranslation } from "react-i18next"
import { BookmarkIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Marker, MarkerContent } from "@workspace/ui/components/marker"

/** A point in the conversation you can return to. */
export function Checkpoint({ onRestore }: { onRestore: () => void }) {
  const { t } = useTranslation("assistant")
  return (
    <Marker variant="separator" className="mt-3">
      <MarkerContent className="inline-flex items-center gap-2">
        <BookmarkIcon className="size-3.5" />
        {t("checkpoint.label")}
        <Button size="xs" variant="outline" onClick={onRestore}>
          {t("checkpoint.restore")}
        </Button>
      </MarkerContent>
    </Marker>
  )
}
