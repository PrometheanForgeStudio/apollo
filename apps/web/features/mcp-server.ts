import { PlugIcon } from "lucide-react"

import type { Feature } from "./types"

export const mcpServer: Feature = {
  id: "mcp_server",
  settings: [
    { key: "mcp", url: "/settings/mcp/", icon: PlugIcon, adminOnly: true },
  ],
}
