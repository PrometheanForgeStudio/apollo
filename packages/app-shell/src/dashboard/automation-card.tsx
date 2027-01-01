"use client"

import { useTranslation } from "react-i18next"

import { api } from "@workspace/app-shell/api"

import { StatCard, useLoad } from "@workspace/app-shell/dashboard/stat-card"

export function AutomationCard() {
  const { t } = useTranslation("settings")
  const triggers = useLoad(() => api.GET("/api/automation"))
  return (
    <StatCard
      title={t("sections.automation")}
      href="/settings/automation/"
      value={triggers && triggers.length}
    />
  )
}
