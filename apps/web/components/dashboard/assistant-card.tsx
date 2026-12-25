"use client"

import { useTranslation } from "react-i18next"

import { api } from "@workspace/api-client"

import { StatCard, useLoad } from "./stat-card"

export function AssistantCard() {
  const { t } = useTranslation("ai")
  const providers = useLoad(() => api.GET("/api/ai/providers"))
  return (
    <StatCard title={t("providers.title")} href="/settings/ai/" value={providers && providers.length} />
  )
}
