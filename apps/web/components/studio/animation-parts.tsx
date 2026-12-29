"use client"

import { useTranslation } from "react-i18next"
import { BlocksIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import type { VersionRecord } from "@/lib/studio/types"
import { AddPartForm } from "@/components/studio/parts/add-part-form"
import { PartList } from "@/components/studio/parts/part-list"
import { PartsPicture } from "@/components/studio/parts/parts-picture"
import { PlaceControls } from "@/components/studio/parts/place-controls"
import { usePartsEditor } from "@/components/studio/parts/use-parts-editor"

export function AnimationParts({
  asset,
  record,
  onStarted,
}: {
  asset: string
  record: VersionRecord
  onStarted: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  const editor = usePartsEditor({ asset, record, onStarted })
  const {
    open,
    setOpen,
    parts,
    mode,
    setMode,
    busy,
    art,
    current,
    change,
    run,
  } = editor

  if (!art) return null

  const anyDrawn = parts.some((p) => p.drawn)

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <BlocksIcon data-icon="inline-start" /> {t("animationParts.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {t("animationParts.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>
              {t("animationParts.description")}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={mode === "add" ? "default" : "outline"}
              size="sm"
              onClick={() => setMode("add")}
            >
              {t("animationParts.addAPart")}
            </Button>
            {anyDrawn ? (
              <Button
                variant={mode === "move" ? "default" : "outline"}
                size="sm"
                onClick={() => setMode("move")}
              >
                {t("animationParts.moveParts")}
              </Button>
            ) : null}
          </div>
          <PartsPicture
            asset={asset}
            record={record}
            path={art.path}
            editor={editor}
          />
          {mode === "add" ? <AddPartForm editor={editor} /> : null}
          {mode === "move" && current?.place ? (
            <PlaceControls current={current} change={change} />
          ) : null}
          <PartList editor={editor} />
          <Button
            className="w-fit"
            onClick={run}
            disabled={!parts.length || busy}
          >
            {anyDrawn
              ? t("animationParts.saveVersion")
              : t("animationParts.drawParts")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
