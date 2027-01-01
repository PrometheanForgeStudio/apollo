"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"

import { pinProject, studio } from "@workspace/studio-web/api"
import { FolderDialog } from "@workspace/studio-web/projects/open-folder"
import type { Project } from "@/lib/studio/types"

export function NewGame() {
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
