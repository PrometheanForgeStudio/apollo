"use client"

import { useTranslation } from "react-i18next"

import { pinProject, studio } from "@workspace/studio-web/api"
import type { Project } from "@workspace/studio-web/types/projects"
import { FolderDialog } from "@workspace/studio-web/projects/open-folder"

/** Makes this tab work on `name`, and agents with it. Every page then starts again. */
export async function switchProject(name: string) {
  await studio(`/projects/${encodeURIComponent(name)}/activate`, {
    method: "POST",
  })
  pinProject(name)
  window.location.assign("/")
}

/** What opening a folder does, in the app's words. */
export type OpenDescription = (isProject: boolean) => string

export function OpenProjectDialog({
  describe,
  onClose,
}: {
  describe: OpenDescription
  onClose: () => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <FolderDialog
      title={t("openProject.title")}
      description={(folders) => describe(!!folders?.is_project)}
      action={t("openProject.action")}
      onClose={onClose}
      onChoose={async (path) => {
        const project = await studio<Project>("/projects/open", {
          method: "POST",
          body: { path },
        })
        pinProject(project.name)
        window.location.assign("/")
      }}
    />
  )
}
