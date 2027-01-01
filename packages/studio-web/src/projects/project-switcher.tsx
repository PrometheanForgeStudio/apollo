"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { ChevronsUpDownIcon, FolderIcon, FolderOpenIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { currentProject, pinProject, useStudio } from "@workspace/studio-web/api"
import {
  OpenProjectDialog,
  switchProject,
  type OpenDescription,
} from "@workspace/studio-web/projects/open-project"
import type { Projects } from "@workspace/studio-web/types/projects"
import { failed } from "@workspace/studio-web/ui"

/** The folder this tab works on, the recent ones, and opening another. */
export function ProjectSwitcher({
  describe,
}: {
  describe: OpenDescription
}) {
  const { t } = useTranslation("studioWeb")
  const { user } = useAuth()
  const { data } = useStudio<Projects>(user.is_admin ? "/projects" : null)
  const [opening, setOpening] = React.useState(false)

  React.useEffect(() => {
    if (!data) return
    const pinned = currentProject()
    // Stay on this project when another tab opens a different one.
    if (!pinned) pinProject(data.active)
    else if (!data.projects.some((p) => p.name === pinned)) {
      pinProject(null)
      window.location.reload()
    }
  }, [data])

  if (!data) return null
  const current = currentProject() ?? data.active
  const open = data.projects.find((p) => p.name === current)
  const others = data.projects.filter((p) => p.name !== current && p.exists)
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger render={<Button variant="outline" size="sm" />}>
          <FolderIcon data-icon="inline-start" />
          <span className="max-w-40 truncate">{open?.title}</span>
          <ChevronsUpDownIcon data-icon="inline-end" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="min-w-64">
          {others.length ? (
            <>
              <DropdownMenuGroup>
                <DropdownMenuLabel>{t("header.recent")}</DropdownMenuLabel>
                {others.slice(0, 8).map((p) => (
                  <DropdownMenuItem
                    key={p.name}
                    onClick={() => switchProject(p.name).catch(failed)}
                  >
                    <span className="grid min-w-0">
                      <span className="truncate">{p.title}</span>
                      <span className="truncate text-xs text-muted-foreground">
                        {p.folder ?? p.library}
                      </span>
                    </span>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuGroup>
              <DropdownMenuSeparator />
            </>
          ) : null}
          <DropdownMenuItem onClick={() => setOpening(true)}>
            <FolderOpenIcon />
            {t("header.openFolder")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {opening ? <OpenProjectDialog
          describe={describe}
          onClose={() => setOpening(false)}
        /> : null}
    </>
  )
}
