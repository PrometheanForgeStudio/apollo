import { useTranslation } from "react-i18next"

import type { OpenDescription } from "@workspace/studio-web/projects/open-project"
import type { ProjectText } from "@workspace/studio-web/projects/project-settings"

/** What a project is here: a game, with an apollo/ folder. */
export function useProjectText(): ProjectText & {
  openDescription: OpenDescription
} {
  const { t } = useTranslation("studio")
  return {
    intro: t("projectPage.intro"),
    openDescription: (isProject) =>
      t(isProject ? "openProject.isProject" : "openProject.willCreate"),
    repository: (path) => t("projectPage.gameRepository", { path }),
    forgetDescription: t("projectPage.forgetDescription"),
  }
}
