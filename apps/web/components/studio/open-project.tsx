"use client"

import { pinProject, studio } from "@/lib/studio/api"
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
  return (
    <FolderDialog
      title="Open folder"
      description={(folders) =>
        folders?.is_project
          ? "This folder is already an Apollo project."
          : "Apollo creates an apollo/ folder inside the one you open to keep every version. Publishing an asset puts it in the game's assets folder."
      }
      action="Open this folder"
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
