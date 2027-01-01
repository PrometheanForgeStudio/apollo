// The optional features. app.json says which are on.
import { APP } from "@/lib/app"

import { assistant } from "./assistant"
import { automation } from "./automation"
import { mcpServer } from "./mcp-server"
import { onboarding } from "./onboarding"
import { studio } from "./studio"
import type { Feature } from "@workspace/app-shell/features"
import { updates } from "./updates"

const ALL: Feature[] = [studio, assistant, updates, mcpServer, automation, onboarding]

export const FEATURES = ALL.filter((f) => APP.features.includes(f.id))

/** Whether this page belongs to a feature that is off. */
export function isDisabledPath(pathname: string): boolean {
  const path = pathname.endsWith("/") ? pathname : `${pathname}/`
  return ALL.filter((f) => !FEATURES.includes(f))
    .flatMap((f) => [...(f.nav ?? []), ...(f.settings ?? [])])
    .some((item) => path.startsWith(item.url))
}
