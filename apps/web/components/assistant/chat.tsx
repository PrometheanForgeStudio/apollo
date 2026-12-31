"use client"

import { useTranslation } from "react-i18next"

import { Assistant, type Panel } from "@workspace/assistant/assistant"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { studioAssistant } from "@/components/studio/assistant-extension"

export function Chat({ panel }: { panel?: Panel }) {
  const { user } = useAuth()
  const { t } = useTranslation("ai")
  // The server refuses everyone else; this is only so they see why.
  if (!user.is_admin) return <p>{t("adminOnly")}</p>
  return <Assistant panel={panel} extension={studioAssistant} />
}
