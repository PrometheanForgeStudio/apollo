import {
  ClipboardCheckIcon,
  CpuIcon,
  FolderTreeIcon,
  GamepadIcon,
  ListChecksIcon,
  PackageIcon,
  TerminalIcon,
} from "lucide-react"

import {
  AssetsCard,
  ReviewsCard,
  RunsCard,
} from "@/components/dashboard/studio-cards"
import { DropModel } from "@/components/studio/drop-model"
import { Notifier, ProjectSwitcher } from "@/components/studio/header"
import { PageLink } from "@/components/studio/page-link"
import { PreviewPanel, PreviewToggle } from "@/components/studio/live-preview"

import type { Feature } from "./types"

export const studio: Feature = {
  id: "studio",
  nav: [
    { titleKey: "assets", url: "/assets/", icon: PackageIcon, adminOnly: true },
    {
      titleKey: "reviews",
      url: "/reviews/",
      icon: ClipboardCheckIcon,
      adminOnly: true,
    },
    { titleKey: "runs", url: "/runs/", icon: ListChecksIcon, adminOnly: true },
    {
      titleKey: "tools",
      url: "/tools/",
      icon: CpuIcon,
      adminOnly: true,
    },
    {
      titleKey: "files",
      url: "/files/",
      icon: FolderTreeIcon,
      adminOnly: true,
    },
    {
      titleKey: "commands",
      url: "/commands/",
      icon: TerminalIcon,
      adminOnly: true,
    },
  ],
  settings: [
    {
      key: "project",
      url: "/settings/project/",
      icon: GamepadIcon,
      adminOnly: true,
    },
  ],
  dashboard: [
    { Card: AssetsCard, adminOnly: true },
    { Card: ReviewsCard, adminOnly: true },
    { Card: RunsCard, adminOnly: true },
  ],
  header: [ProjectSwitcher, Notifier, PreviewToggle],
  overlays: [PageLink, DropModel],
  panels: [PreviewPanel],
}
