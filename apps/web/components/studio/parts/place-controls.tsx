"use client"

import { useTranslation } from "react-i18next"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Slider } from "@workspace/ui/components/slider"
import { Muted } from "@/components/studio/common"
import type { Part } from "./model"

/** Size, angle and redraw of the part picked for moving. */
export function PlaceControls({
  current,
  change,
}: {
  current: Part
  change: (name: string, next: Partial<Part>) => void
}) {
  const { t } = useTranslation("studio")
  if (!current.place) return null
  return (
    <div className="flex flex-wrap items-center gap-4 text-xs">
      <Muted>{t("animationParts.dragToMove", { name: current.name })}</Muted>
      <label className="flex items-center gap-2">
        {t("animationParts.size")}
        <Slider
          min={0.02}
          max={1.5}
          step={0.005}
          value={[current.place.size]}
          onValueChange={(value) =>
            change(current.name, {
              place: {
                ...current.place!,
                size: Array.isArray(value) ? value[0]! : value,
              },
            })
          }
          aria-label={t("animationParts.size")}
          className="w-32"
        />
      </label>
      <label className="flex items-center gap-2">
        {t("animationParts.angle")}
        <Slider
          min={-180}
          max={180}
          step={1}
          value={[current.place.angle]}
          onValueChange={(value) =>
            change(current.name, {
              place: {
                ...current.place!,
                angle: Array.isArray(value) ? value[0]! : value,
              },
            })
          }
          aria-label={t("animationParts.angle")}
          className="w-32"
        />
      </label>
      <label className="flex items-center gap-2">
        <Checkbox
          checked={current.again ?? false}
          onCheckedChange={(checked) =>
            change(current.name, { again: checked })
          }
        />
        {t("animationParts.drawAgain")}
      </label>
    </div>
  )
}
