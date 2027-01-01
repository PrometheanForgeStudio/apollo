import { useTranslation } from "react-i18next"

import { Toned, type TONE } from "@workspace/studio-web/assets/badges"
import type { AssessmentLevel } from "@/lib/studio/types"

const FIT = {
  suitable: ["badges.suitable", "ok"],
  reduced: ["badges.reduced", "warn"],
  "not-installed": ["badges.notInstalled", "muted"],
  "other-machine": ["badges.otherMachine", "info"],
  external: ["badges.external", "info"],
  unsupported: ["badges.unsupported", "bad"],
} as const satisfies Record<AssessmentLevel, readonly [string, keyof typeof TONE]>

export function FitBadge({ level }: { level: AssessmentLevel }) {
  const { t } = useTranslation("studio")
  const [key, tone] = FIT[level] ?? FIT["not-installed"]
  return <Toned tone={tone}>{t(key)}</Toned>
}
