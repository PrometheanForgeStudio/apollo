"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { useDroppable } from "@dnd-kit/core"
import { Badge } from "@workspace/ui/components/badge"
import { Muted } from "@workspace/studio-web/ui"
import type { Column } from "@workspace/studio-web/board/columns"

export function Lane({
  column,
  count,
  children,
}: {
  column: Column
  count: number
  children: React.ReactNode
}) {
  const { t } = useTranslation("studioWeb")
  const { setNodeRef, isOver } = useDroppable({ id: column })
  return (
    <section
      ref={setNodeRef}
      aria-label={t(`board.columns.${column}`)}
      className={`flex w-72 shrink-0 flex-col gap-2 rounded-xl border p-2 ${
        isOver ? "bg-muted" : "bg-muted/30"
      } ${column === "agent" && count ? "border-primary" : ""}`}
    >
      <h2 className="flex items-center gap-2 px-1 text-sm font-semibold">
        {t(`board.columns.${column}`)}
        <Badge variant="secondary">{count}</Badge>
      </h2>
      {children}
      {count ? null : <Muted>{t("board.empty")}</Muted>}
    </section>
  )
}
