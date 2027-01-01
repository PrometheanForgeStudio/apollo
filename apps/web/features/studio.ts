import {
  ClipboardCheckIcon,
  CpuIcon,
  FlaskConicalIcon,
  BookOpenIcon,
  FolderTreeIcon,
  GamepadIcon,
  ListChecksIcon,
  PackageIcon,
  PlayIcon,
  SquareKanbanIcon,
  WorkflowIcon,
} from "lucide-react"

import {
  AssetsCard,
  ReviewsCard,
  RunsCard,
} from "@/components/dashboard/studio-cards"
import {
  BriefCard,
  EngineCard,
  TasksCard,
} from "@/components/dashboard/overview-cards"
import { DropModel } from "@/components/studio/drop-model"
import { Notifier, ProjectSwitcher } from "@/components/studio/header"
import { PageLink } from "@workspace/studio-web/page/page-link"
import { PreviewPanel, PreviewToggle } from "@/components/studio/live-preview"

import type { Feature } from "@workspace/app-shell/features"

export const studio: Feature = {
  id: "studio",
  nav: [
    {
      titleKey: "board",
      area: "build",
      url: "/board/",
      icon: SquareKanbanIcon,
      adminOnly: true,
    },
    {
      titleKey: "design",
      area: "build",
      url: "/design/",
      icon: BookOpenIcon,
      adminOnly: true,
    },
    {
      titleKey: "play",
      area: "build",
      url: "/play/",
      icon: PlayIcon,
      adminOnly: true,
    },
    {
      titleKey: "assets",
      area: "assets",
      url: "/assets/",
      icon: PackageIcon,
      adminOnly: true,
    },
    {
      titleKey: "workflows",
      area: "assets",
      url: "/workflows/",
      icon: WorkflowIcon,
      adminOnly: true,
    },
    {
      titleKey: "labs",
      area: "assets",
      url: "/quick-tasks/",
      icon: FlaskConicalIcon,
      adminOnly: true,
    },
    {
      titleKey: "reviews",
      area: "activity",
      url: "/reviews/",
      icon: ClipboardCheckIcon,
      adminOnly: true,
    },
    {
      titleKey: "runs",
      area: "activity",
      url: "/runs/",
      icon: ListChecksIcon,
      adminOnly: true,
    },
    {
      titleKey: "tools",
      area: "tools",
      url: "/tools/",
      icon: CpuIcon,
      adminOnly: true,
    },
    {
      titleKey: "files",
      area: "assets",
      url: "/files/",
      icon: FolderTreeIcon,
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
    { Card: EngineCard, adminOnly: true },
    { Card: AssetsCard, adminOnly: true },
    { Card: ReviewsCard, adminOnly: true },
    { Card: RunsCard, adminOnly: true },
    { Card: BriefCard, adminOnly: true },
    { Card: TasksCard, adminOnly: true },
  ],
  header: [ProjectSwitcher, Notifier, PreviewToggle],
  overlays: [PageLink, DropModel],
  panels: [PreviewPanel],
}
