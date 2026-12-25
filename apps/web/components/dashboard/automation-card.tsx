"use client"

import { useTranslation } from "react-i18next"

import { api } from "@workspace/api-client"

import { StatCard, useLoad } from "./stat-card"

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
