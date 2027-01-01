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
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Label } from "@workspace/ui/components/label"

import {
  Confirm,
  Muted,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { FolderDialog } from "@/components/studio/open-folder"
import {
  OpenProjectDialog,
  switchProject,
} from "@/components/studio/open-project"
import { currentProject, pinProject, studio, useStudio } from "@workspace/studio-web/api"
import type { Project, Projects } from "@/lib/studio/types"

function AssetsDir({
  project,
  onSaved,
}: {
  project: Project
  onSaved: () => void
}) {
  const { t } = useTranslation(["studio", "common"])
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

function NewGame() {
  const { t } = useTranslation("studio")
  const [name, setName] = React.useState("")
  const [engine, setEngine] = React.useState("godot")
  const [choosing, setChoosing] = React.useState(false)
  return (
    <form
      className="grid gap-1.5"
      onSubmit={(e) => {
        e.preventDefault()
        setChoosing(true)
      }}
    >
      <Label htmlFor="new-game">{t("projectPage.newGame")}</Label>
      <div className="flex gap-2">
        <NativeSelect
          aria-label={t("projectPage.engine")}
          value={engine}
          onChange={(e) => setEngine(e.target.value)}
        >
          <NativeSelectOption value="godot">Godot</NativeSelectOption>
          <NativeSelectOption value="threejs">three.js</NativeSelectOption>
          <NativeSelectOption value="unreal">Unreal (C++)</NativeSelectOption>
        </NativeSelect>
        <Input
          id="new-game"
          value={name}
          maxLength={80}
          onChange={(e) => setName(e.target.value)}
        />
        <Button type="submit" variant="outline" disabled={!name.trim()}>
          {t("projectPage.chooseWhere")}
        </Button>
      </div>
      {choosing ? (
        <FolderDialog
          title={t("projectPage.newGame")}
          description={() => t("projectPage.newGameDescription", { name })}
          action={t("projectPage.createHere")}
          onClose={() => setChoosing(false)}
          onChoose={async (parent) => {
            const project = await studio<Project>("/projects/new-game", {
              method: "POST",
              body: { parent, name, engine },
            })
            pinProject(project.name)
            window.location.assign("/")
          }}
        />
      ) : null}
    </form>
  )
}

export default function ProjectSettingsPage() {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<Projects>("/projects")
  const [opening, setOpening] = React.useState(false)
  const [importing, setImporting] = React.useState(false)
  const [removing, setRemoving] = React.useState<Project | null>(null)
  const current = data ? (currentProject() ?? data.active) : null
  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <div className="flex flex-wrap items-center gap-3">
        <Muted>{t("projectPage.intro")}</Muted>
        <Button className="ml-auto" onClick={() => setOpening(true)}>
          {t("projectPage.openFolder")}
        </Button>
      </div>
      <NewGame />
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
                  ? t("projectPage.gameRepository", { path: p.repo_root })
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
      {opening ? <OpenProjectDialog onClose={() => setOpening(false)} /> : null}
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
        description={t("projectPage.forgetDescription")}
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
