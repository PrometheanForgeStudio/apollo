import { PlugIcon } from "lucide-react"

import type { Feature } from "@workspace/app-shell/features"

export const mcpServer: Feature = {
  id: "mcp_server",
  settings: [
    { key: "mcp", url: "/settings/mcp/", icon: PlugIcon, adminOnly: true },
  ],
}
