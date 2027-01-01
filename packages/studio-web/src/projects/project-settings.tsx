"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import {
  Confirm,
  Muted,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { FolderDialog } from "@workspace/studio-web/projects/open-folder"
import {
  OpenProjectDialog,
  switchProject,
  type OpenDescription,
} from "@workspace/studio-web/projects/open-project"
import { currentProject, pinProject, studio, useStudio } from "@workspace/studio-web/api"
import type { Project, Projects } from "@workspace/studio-web/types/projects"

function AssetsDir({
  project,
  onSaved,
}: {
  project: Project
  onSaved: () => void
}) {
  const { t } = useTranslation(["studioWeb", "common"])
  const [value, setValue] = React.useState(project.assets_dir ?? "")
  return (
    <form
      className="grid gap-1.5"
      onSubmit={async (e) => {
        e.preventDefault()
        try {
          await studio("/projects/assets-dir", {
            method: "PUT",
            body: { assets_dir: value },
          })
          done(t("projectPage.saved"))
          onSaved()
        } catch (err) {
          failed(err)
        }
      }}
    >
      <Label htmlFor="assets-dir">{t("projectPage.publishedTo")}</Label>
      <div className="flex gap-2">
        <Input
          id="assets-dir"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          className="font-mono text-xs"
        />
        <Button
          type="submit"
          variant="outline"
          disabled={!value || value === project.assets_dir}
        >
          {t("common:save")}
        </Button>
      </div>
      <Muted>{t("projectPage.assetsDirHint")}</Muted>
    </form>
  )
}

/** The app's words for what a project is. */
export type ProjectText = {
  intro: string
  openDescription: OpenDescription
  /** A project that is a repository rather than a folder. */
  repository: (path: string) => string
  forgetDescription: string
}

/** The projects on the server. `create` is the app's way to make a new one. */
export function ProjectSettings({
  text,
  create,
}: {
  text: ProjectText
  create?: React.ReactNode
}) {
  const { t } = useTranslation("studioWeb")
  const { data, error, reload } = useStudio<Projects>("/projects")
  const [opening, setOpening] = React.useState(false)
  const [importing, setImporting] = React.useState(false)
  const [removing, setRemoving] = React.useState<Project | null>(null)
  const current = data ? (currentProject() ?? data.active) : null
  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <div className="flex flex-wrap items-center gap-3">
        <Muted>{text.intro}</Muted>
        <Button className="ml-auto" onClick={() => setOpening(true)}>
          {t("projectPage.openFolder")}
        </Button>
      </div>
      {create}
      {data?.projects.map((p) => (
        <Card key={p.name}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {p.title}{" "}
              {p.name === current ? (
                <Badge variant="outline">{t("projectPage.openBadge")}</Badge>
              ) : null}
            </CardTitle>
            <CardDescription className="break-all">
              {p.folder ??
                (p.repo_root
                  ? text.repository(p.repo_root)
                  : t("projectPage.noFolder"))}
              {p.exists ? "" : ` ${t("projectPage.folderMissing")}`}
              <br />
              {t("projectPage.library", { path: p.library })}
            </CardDescription>
            <CardAction className="flex gap-2">
              {p.name === current && p.folder ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setImporting(true)}
                >
                  {t("projectPage.importAssets")}
                </Button>
              ) : null}
              {p.name !== current && p.exists ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => switchProject(p.name).catch(failed)}
                >
                  {t("projectPage.open")}
                </Button>
              ) : null}
              {p.name !== "default" && p.name !== current ? (
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => setRemoving(p)}
                >
                  {t("projectPage.forget")}
                </Button>
              ) : null}
            </CardAction>
          </CardHeader>
          {p.name === current && p.folder ? (
            <CardContent>
              <AssetsDir project={p} onSaved={reload} />
            </CardContent>
          ) : null}
        </Card>
      ))}
      {opening ? <OpenProjectDialog
          describe={text.openDescription}
          onClose={() => setOpening(false)}
        /> : null}
      {importing ? (
        <FolderDialog
          title={t("projectPage.importAssets")}
          description={() => t("projectPage.importDescription")}
          action={t("projectPage.copyFromFolder")}
          onClose={() => setImporting(false)}
          onChoose={async (path) => {
            const found = await studio<{ copied: string[]; skipped: string[] }>(
              "/projects/import",
              { method: "POST", body: { path } }
            )
            done(
              t("projectPage.copied", { count: found.copied.length }),
              found.skipped.length
                ? t("projectPage.skipped", { count: found.skipped.length })
                : undefined
            )
            reload()
          }}
        />
      ) : null}
      <Confirm
        open={!!removing}
        title={t("projectPage.forgetTitle", { title: removing?.title })}
        description={text.forgetDescription}
        action={t("projectPage.forget")}
        destructive
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await studio(`/projects/${removing!.name}`, { method: "DELETE" })
          reload()
        }}
      />
    </div>
  )
}
