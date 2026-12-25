import { ArrowRightIcon } from "lucide-react"

import { UpdatesCard } from "@/components/dashboard/updates-card"

import type { Feature } from "./types"

export const updates: Feature = {
  id: "updates",
  settings: [{ key: "updates", url: "/settings/updates/", icon: ArrowRightIcon, adminOnly: true }],
  dashboard: [{ Card: UpdatesCard }],
}
