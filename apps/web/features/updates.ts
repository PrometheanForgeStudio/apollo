import { ArrowRightIcon } from "lucide-react"

import { UpdatesCard } from "@workspace/app-shell/dashboard/updates-card"

import type { Feature } from "@workspace/app-shell/features"

export const updates: Feature = {
  id: "updates",
  settings: [{ key: "updates", url: "/settings/updates/", icon: ArrowRightIcon, adminOnly: true }],
  dashboard: [{ Card: UpdatesCard }],
}
