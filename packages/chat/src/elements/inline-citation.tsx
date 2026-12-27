"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  HoverCard,
  HoverCardContent,
  HoverCardTrigger,
} from "@workspace/ui/components/hover-card"

/** A source in the sentence, which opens on hover. */
export function InlineCitation({
  href,
  children,
}: {
  href: string
  /** What the link says. */
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const host = new URL(href).hostname.replace(/^www\./, "")
  return (
    <>
      {children}{" "}
      <HoverCard>
        <HoverCardTrigger
          delay={10}
          closeDelay={100}
          render={<Button variant="secondary" size="xs" />}
        >
          {host}
        </HoverCardTrigger>
        <HoverCardContent className="flex w-64 flex-col gap-1">
          <div className="font-medium">{children}</div>
          <p className="break-all text-muted-foreground">{href}</p>
          <a
            href={href}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-muted-foreground underline-offset-4 hover:underline"
          >
            {host}
            <span className="sr-only"> {t("newTab")}</span>
          </a>
        </HoverCardContent>
      </HoverCard>
    </>
  )
}
