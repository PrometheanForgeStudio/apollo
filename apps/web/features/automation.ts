import { TimerIcon } from "lucide-react"

import { AutomationCard } from "@/components/dashboard/automation-card"

import type { Feature } from "./types"

export const automation: Feature = {
  id: "automation",
  settings: [
    {
      key: "automation",
      url: "/settings/automation/",
      icon: TimerIcon,
      adminOnly: true,
    },
  ],
  dashboard: [{ Card: AutomationCard, adminOnly: true }],
}
