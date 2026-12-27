"use client"

import { useTranslation } from "react-i18next"
import { ShieldQuestionIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemMedia,
  ItemTitle,
} from "@workspace/ui/components/item"

import { CodeViewer } from "@workspace/chat/code-viewer"

/** A prompt to approve or deny a tool before it runs. What it would do is shown:
 * nobody should approve blind. */
export function Confirmation({
  name,
  args,
  choice,
  onDecide,
}: {
  name: string
  args: string
  choice?: boolean
  onDecide: (approved: boolean) => void
}) {
  const { t } = useTranslation("assistant")
  return (
    <div className="flex w-full min-w-0 flex-col gap-2">
      <Item variant="outline" size="sm">
        <ItemMedia variant="icon">
          <ShieldQuestionIcon />
        </ItemMedia>
        <ItemContent>
          <ItemTitle className="font-mono break-all">{name}</ItemTitle>
          <ItemDescription>{t("tool.waiting")}</ItemDescription>
        </ItemContent>
        <ItemActions>
          <Button
            size="sm"
            variant={choice === false ? "destructive" : "outline"}
            aria-pressed={choice === false}
            onClick={() => onDecide(false)}
          >
            {t("tool.deny")}
          </Button>
          <Button
            size="sm"
            variant={choice === false ? "outline" : "default"}
            aria-pressed={choice === true}
            onClick={() => onDecide(true)}
          >
            {t("tool.approve")}
          </Button>
        </ItemActions>
      </Item>
      <CodeViewer title={t("tool.arguments")} code={args} language="json" />
    </div>
  )
}
