"use client"

import { ProjectSettings } from "@workspace/studio-web/projects/project-settings"

import { NewGame } from "@/components/studio/new-game"
import { useProjectText } from "@/components/studio/project-text"

export default function ProjectSettingsPage() {
  return <ProjectSettings text={useProjectText()} create={<NewGame />} />
}
