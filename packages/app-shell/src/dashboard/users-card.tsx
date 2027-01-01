"use client"

import { useTranslation } from "react-i18next"

import { api } from "@workspace/app-shell/api"

import { StatCard, useLoad } from "@workspace/app-shell/dashboard/stat-card"

export function UsersCard() {
  const { t } = useTranslation("settings")
  const users = useLoad(() => api.GET("/api/users"))
  return (
    <StatCard title={t("sections.users")} href="/settings/users/" value={users && users.length} />
  )
}
