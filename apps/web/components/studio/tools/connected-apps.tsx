"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { StatusBadge } from "@workspace/studio-web/assets/badges"
import { Muted, Problem } from "@workspace/studio-web/ui"
import { useStudio } from "@workspace/studio-web/api"
import type { Integration } from "@/lib/studio/types"

export function ConnectedApps() {
  const { t } = useTranslation(["studio", "common"])
  const { data, error } = useStudio<Integration[]>("/connected", 15000)
  const [open, setOpen] = React.useState<string | null>(null)
  const embedded = data?.find((app) => app.id === open && app.url)
  return (
    <div className="grid gap-4">
      <Problem error={error} />
      {!data && !error ? <Muted>{t("toolsPage.checking")}</Muted> : null}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {data?.map((app) => (
          <Card key={app.id}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                {app.name} <StatusBadge status={app.state} />
              </CardTitle>
              <CardDescription>{app.role}</CardDescription>
              {app.url ? (
                <CardAction>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setOpen(open === app.id ? null : app.id)}
                  >
                    {open === app.id ? t("common:close") : t("toolsPage.open")}
                  </Button>
                </CardAction>
              ) : null}
            </CardHeader>
            <CardContent className="grid gap-1 text-xs break-words text-muted-foreground">
              <span>{app.detail}</span>
              {app.state !== "running" && app.start ? (
                <span>
                  {t("toolsPage.startIt")} <code>{app.start}</code>
                </span>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
      {embedded?.url ? (
        <Card>
          <CardHeader>
            <CardTitle>{embedded.name}</CardTitle>
            <CardAction>
              <a
                href={embedded.url}
                target="_blank"
                rel="noreferrer"
                className="text-sm underline underline-offset-4"
              >
                {t("toolsPage.newTab")}
              </a>
            </CardAction>
          </CardHeader>
          <CardContent>
            <iframe
              src={embedded.url}
              title={embedded.name}
              className="h-[75vh] w-full rounded-lg border"
            />
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
