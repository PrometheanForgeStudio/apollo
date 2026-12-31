import { BotIcon, BrainIcon, CpuIcon } from "lucide-react"

import { AssistantPanel, AssistantToggle } from "@/components/assistant/panel"
import { AssistantCard } from "@workspace/app-shell/dashboard/assistant-card"

import type { Feature } from "@workspace/app-shell/features"

export const assistant: Feature = {
  id: "assistant",
  nav: [{ titleKey: "assistant", url: "/assistant/", icon: BotIcon, adminOnly: true, area: "build" }],
  settings: [
    { key: "ai", url: "/settings/ai/", icon: CpuIcon, adminOnly: true },
    { key: "agent", url: "/settings/agent/", icon: BrainIcon, adminOnly: true },
  ],
  dashboard: [{ Card: AssistantCard, adminOnly: true }],
  header: [AssistantToggle],
  panels: [AssistantPanel],
}
