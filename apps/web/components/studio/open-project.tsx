"use client"

import { useTranslation } from "react-i18next"

import { pinProject, studio } from "@workspace/studio-web/api"
import type { Project } from "@/lib/studio/types"
import { FolderDialog } from "./open-folder"

/** Makes this tab work on `name`, and agents with it. Every page then starts again. */
export async function switchProject(name: string) {
  await studio(`/projects/${encodeURIComponent(name)}/activate`, {
    method: "POST",
  })
  pinProject(name)
  window.location.assign("/")
}

export function OpenProjectDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation("studio")
  return (
    <FolderDialog
      title={t("openProject.title")}
      description={(folders) =>
        t(
          folders?.is_project
            ? "openProject.isProject"
            : "openProject.willCreate"
        )
      }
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
