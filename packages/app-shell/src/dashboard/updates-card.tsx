"use client"

import { useTranslation } from "react-i18next"

import { api } from "@workspace/app-shell/api"
import { Badge } from "@workspace/ui/components/badge"

import { useAuth } from "@workspace/app-shell/auth-provider"

import { StatCard, useLoad } from "@workspace/app-shell/dashboard/stat-card"

export function UpdatesCard() {
  const { t } = useTranslation("settings")
  const { user } = useAuth()
  const status = useLoad(() => api.GET("/api/settings/update"))
  return (
    <StatCard
      title={t("updates.installed")}
      href={user.is_admin ? "/settings/updates/" : undefined}
      value={status && status.installed}
    >
      {status?.update_available && <Badge>{t("updates.updateAvailable")}</Badge>}
    </StatCard>
  )
}
