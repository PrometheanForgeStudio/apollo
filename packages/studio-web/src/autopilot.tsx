"use client"

import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"

import { studio } from "@workspace/studio-web/api"
import type { Autopilot, Task } from "@workspace/studio-web/types/tasks"
import { failed, Muted } from "@workspace/studio-web/ui"

/** The open game's switch for tasks that start by themselves. */
export function AutoSwitch({
  autopilot,
  reload,
}: {
  autopilot: Autopilot | undefined
  reload: () => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <div className="flex items-start gap-3">
      <Switch
        id="autopilot"
        checked={autopilot?.on ?? false}
        onCheckedChange={async (on) => {
          try {
            await studio("/autopilot", { method: "PUT", body: { on } })
            reload()
          } catch (e) {
            failed(e)
          }
        }}
      />
      <div className="grid gap-1 text-sm">
        <Label htmlFor="autopilot">{t("auto.switch")}</Label>
        <Muted>{t("auto.help")}</Muted>
        {autopilot?.on && autopilot.problem ? (
          <p className="text-destructive">{autopilot.problem}</p>
        ) : null}
      </div>
    </div>
  )
}

/** Where a task that started by itself is, and what the reviewer said. */
export function AutoState({ auto }: { auto: NonNullable<Task["auto"]> }) {
  const { t } = useTranslation("studioWeb")
  return (
    <div className="grid justify-items-start gap-1 py-1 text-sm">
      <Badge variant={auto.stage === "stopped" ? "destructive" : "secondary"}>
        {auto.stage === "stopped" && auto.reason
          ? t(`auto.reason.${auto.reason}`)
          : t(auto.waiting ? "auto.waiting" : `auto.stage.${auto.stage}`)}
      </Badge>
      {auto.detail ? (
        <details className="text-muted-foreground">
          <summary className="cursor-pointer">{t("auto.said")}</summary>
          <p className="whitespace-pre-wrap">{auto.detail}</p>
        </details>
      ) : null}
    </div>
  )
}
