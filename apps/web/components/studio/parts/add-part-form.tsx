"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import type { PartsEditor } from "./use-parts-editor"

export function AddPartForm({ editor }: { editor: PartsEditor }) {
  const { t } = useTranslation("studio")
  const { name, setName, describe, setDescribe, box, taken, add } = editor
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Input
        value={name}
        onChange={(e) => setName(e.target.value)}
        maxLength={40}
        aria-label={t("animationParts.partName")}
        placeholder={t("animationParts.partNamePlaceholder")}
        className="w-48"
      />
      <Input
        value={describe}
        onChange={(e) => setDescribe(e.target.value)}
        maxLength={300}
        aria-label={t("animationParts.whatToDraw")}
        placeholder={t("animationParts.whatToDrawPlaceholder")}
        className="min-w-56 flex-1"
      />
      <Button
        variant="outline"
        onClick={add}
        disabled={
          !box ||
          box[2] - box[0] < 0.02 ||
          box[3] - box[1] < 0.02 ||
          !name.trim() ||
          taken
        }
      >
        {t("animationParts.addPart")}
      </Button>
    </div>
  )
}
