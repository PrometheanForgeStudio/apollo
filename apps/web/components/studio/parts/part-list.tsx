"use client"

import { useTranslation } from "react-i18next"
import { ArrowDownIcon, ArrowUpIcon, CrosshairIcon, XIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import type { PartsEditor } from "./use-parts-editor"

/** The parts in the order they are laid, the first one under the rest. */
export function PartList({ editor }: { editor: PartsEditor }) {
  const { t } = useTranslation("studio")
  const { parts, setParts, picked, setPicked, mode, setMode, move } = editor
  return (
    <ul className="grid gap-1">
      {parts.map((p, i) => (
        <li key={p.name} className="flex items-center gap-1 text-sm">
          <Button
            variant={p.name === picked ? "secondary" : "ghost"}
            size="sm"
            className="min-w-32 justify-start font-mono text-xs"
            onClick={() => setPicked(p.name)}
          >
            {p.name}
          </Button>
          <Button
            variant={
              mode === "pivot" && p.name === picked ? "default" : "ghost"
            }
            size="sm"
            onClick={() => {
              setPicked(p.name)
              setMode("pivot")
            }}
          >
            <CrosshairIcon data-icon="inline-start" />{" "}
            {mode === "pivot" && p.name === picked
              ? t("animationParts.clickJoint")
              : p.pivot
                ? t("animationParts.movePivot")
                : t("animationParts.setPivot")}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("animationParts.layUnder")}
            onClick={() => move(i, -1)}
            disabled={i === 0}
          >
            <ArrowUpIcon />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("animationParts.layOver")}
            onClick={() => move(i, 1)}
            disabled={i === parts.length - 1}
          >
            <ArrowDownIcon />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("animationParts.removePart")}
            onClick={() => setParts(parts.filter((q) => q.name !== p.name))}
          >
            <XIcon />
          </Button>
        </li>
      ))}
    </ul>
  )
}
