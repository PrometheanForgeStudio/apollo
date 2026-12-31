import { CompassIcon } from "lucide-react"

import type { Feature } from "@workspace/app-shell/features"

export const onboarding: Feature = {
  id: "onboarding",
  settings: [
    { key: "onboarding", url: "/onboarding/", icon: CompassIcon, adminOnly: true },
  ],
}
