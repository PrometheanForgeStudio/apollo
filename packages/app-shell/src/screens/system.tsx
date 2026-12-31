"use client"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Switch } from "@workspace/ui/components/switch"
import { toast } from "@workspace/ui/components/toast"
import { useCallback, useEffect, useState } from "react"

type SystemSettings = Schemas["SystemSettings"]

export function SystemPage() {
  const { t } = useTranslation("settings")
  const [settings, setSettings] = useState<SystemSettings | null>(null)
  const [saving, setSaving] = useState(false)

  const load = useCallback(async () => {
    const { data, error } = await api.GET("/api/settings/system")
    if (data) setSettings(data)
    else toast.add({ title: errorMessage(error), type: "error" })
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function update(next: Partial<SystemSettings>, title: string) {
    if (!settings) return
    setSaving(true)
    const { data, error } = await api.PUT("/api/settings/system", {
      body: { ...settings, ...next },
    })
    setSaving(false)
    if (data) {
      setSettings(data)
      toast.add({ title, type: "success" })
    } else {
      toast.add({ title: errorMessage(error, t("system.saveFailed")), type: "error" })
    }
  }

  return (
    <div className="flex flex-col gap-4 md:gap-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("system.title")}</CardTitle>
          <CardDescription>{t("system.description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {settings === null ? (
            <div className="h-24 animate-pulse rounded-md bg-muted" />
          ) : (
            <>
              <div className="space-y-2">
                <label htmlFor="terminal-enabled" className="text-sm font-medium">{t("system.terminal.label")}</label>
                <Switch
                  id="terminal-enabled"
                  checked={settings.terminal_enabled}
                  onCheckedChange={(v) =>
                    update({ terminal_enabled: v }, "Terminal updated")
                  }
                  disabled={saving}
                />
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
