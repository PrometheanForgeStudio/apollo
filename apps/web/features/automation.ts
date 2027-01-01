import { TimerIcon } from "lucide-react"

import { AutomationCard } from "@workspace/app-shell/dashboard/automation-card"

import type { Feature } from "@workspace/app-shell/features"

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
