"use client"

import { useTranslation } from "react-i18next"

import {
  HoverCard,
  HoverCardContent,
  HoverCardTrigger,
} from "@workspace/ui/components/hover-card"
import { InputGroupButton } from "@workspace/ui/components/input-group"
import { Progress } from "@workspace/ui/components/progress"

/** How much of the model's context window the conversation has used. */
export function Context({
  used,
  limit,
  cost,
}: {
  used: number
  limit: number
  cost: number
}) {
  const { t, i18n } = useTranslation("assistant")
  const percent = Math.min(100, Math.round((used / limit) * 100))
  const number = new Intl.NumberFormat(i18n.language, { notation: "compact" })
  return (
    <HoverCard>
      <HoverCardTrigger
        delay={10}
        closeDelay={100}
        render={<InputGroupButton type="button" size="xs" />}
      >
        {t("context.percent", { percent })}
      </HoverCardTrigger>
      <HoverCardContent className="flex w-64 flex-col gap-3">
        <div className="flex items-center justify-between gap-3 text-sm">
          <span className="font-medium">{t("context.title")}</span>
          <span className="text-muted-foreground">
            {number.format(used)} / {number.format(limit)}
          </span>
        </div>
        <Progress value={percent} aria-label={t("context.title")} />
        {cost > 0 && (
          <p className="text-xs text-muted-foreground">
            {t("context.cost", { cost: cost.toFixed(4) })}
          </p>
        )}
      </HoverCardContent>
    </HoverCard>
  )
}
