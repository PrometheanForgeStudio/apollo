"use client"

import * as React from "react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import { Confirm, Muted, Problem, done, failed } from "@/components/studio/common"
import { FolderDialog } from "@/components/studio/open-folder"
import { OpenProjectDialog, switchProject } from "@/components/studio/open-project"
import { currentProject, studio, useStudio } from "@/lib/studio/api"
import type { Project, Projects } from "@/lib/studio/types"

function AssetsDir({ project, onSaved }: { project: Project; onSaved: () => void }) {
  const [value, setValue] = React.useState(project.assets_dir ?? "")
  return (
    <form
      className="grid gap-1.5"
      onSubmit={async (e) => {
        e.preventDefault()
        try {
          await studio("/projects/assets-dir", { method: "PUT", body: { assets_dir: value } })
          done("Saved")
          onSaved()
        } catch (err) {
          failed(err)
        }
      }}
    >
      <Label htmlFor="assets-dir">Published assets go to</Label>
      <div className="flex gap-2">
        <Input id="assets-dir" value={value} onChange={(e) => setValue(e.target.value)} className="font-mono text-xs" />
        <Button type="submit" variant="outline" disabled={!value || value === project.assets_dir}>Save</Button>
      </div>
      <Muted>A folder inside the project, sorted by type. Publishing an asset again moves it here.</Muted>
    </form>
  )
}

export default function ProjectSettingsPage() {
  const { data, error, reload } = useStudio<Projects>("/projects")
  const [opening, setOpening] = React.useState(false)
  const [importing, setImporting] = React.useState(false)
  const [removing, setRemoving] = React.useState<Project | null>(null)
  const current = data ? (currentProject() ?? data.active) : null
  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <div className="flex flex-wrap items-center gap-3">
        <Muted>A project is a folder on the server. Its assets live in its apollo/ folder.</Muted>
        <Button className="ml-auto" onClick={() => setOpening(true)}>Open folder</Button>
      </div>
      {data?.projects.map((p) => (
        <Card key={p.name}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">{p.title} {p.name === current ? <Badge variant="outline">Open</Badge> : null}</CardTitle>
            <CardDescription className="break-all">
              {p.folder ?? (p.repo_root ? `Game repository: ${p.repo_root}` : "Used when no folder is open.")}
              {p.exists ? "" : " (that folder doesn't exist)"}
              <br />
              Assets: {p.library}
            </CardDescription>
            <CardAction className="flex gap-2">
              {p.name === current && p.folder ? (
                <Button size="sm" variant="outline" onClick={() => setImporting(true)}>Import assets</Button>
              ) : null}
              {p.name !== current && p.exists ? (
                <Button size="sm" variant="outline" onClick={() => switchProject(p.name).catch(failed)}>Open</Button>
              ) : null}
              {p.name !== "default" && p.name !== current ? (
                <Button size="sm" variant="destructive" onClick={() => setRemoving(p)}>Forget</Button>
              ) : null}
            </CardAction>
          </CardHeader>
          {p.name === current && p.folder ? (
            <CardContent><AssetsDir project={p} onSaved={reload} /></CardContent>
          ) : null}
        </Card>
      ))}
      {opening ? <OpenProjectDialog onClose={() => setOpening(false)} /> : null}
      {importing ? (
        <FolderDialog
          title="Import assets"
          description={() => "Choose an asset library folder. Its assets are copied into this project; the originals stay where they are."}
          action="Copy from this folder"
          onClose={() => setImporting(false)}
          onChoose={async (path) => {
            const found = await studio<{ copied: string[]; skipped: string[] }>("/projects/import", { method: "POST", body: { path } })
            done(`Copied ${found.copied.length} assets`, found.skipped.length ? `${found.skipped.length} were already here.` : undefined)
            reload()
          }}
        />
      ) : null}
      <Confirm
        open={!!removing}
        title={`Forget ${removing?.title}?`}
        description="Apollo takes it off the list. No files are touched."
        action="Forget"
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
