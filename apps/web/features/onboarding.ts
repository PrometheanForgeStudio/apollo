import { CompassIcon } from "lucide-react"

import type { Feature } from "./types"

export const onboarding: Feature = {
  id: "onboarding",
  settings: [
    { key: "onboarding", url: "/onboarding/", icon: CompassIcon, adminOnly: true },
  ],
}
