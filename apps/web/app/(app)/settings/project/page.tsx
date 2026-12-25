"use client"

import * as React from "react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import { Confirm, Muted, Problem, done, failed } from "@/components/studio/common"
import { studio, useStudio } from "@/lib/studio/api"
import type { Project, Projects } from "@/lib/studio/types"

function ProjectForm({ project, onSaved }: { project?: Project; onSaved: () => void }) {
  const [name, setName] = React.useState(project?.name ?? "")
  const [repo, setRepo] = React.useState(project?.repo_root ?? "")
  const [library, setLibrary] = React.useState("")
  const prefix = project?.name ?? "new"
  return (
    <form
      className="grid gap-3"
      onSubmit={async (e) => {
        e.preventDefault()
        try {
          await studio(`/projects/${encodeURIComponent(name)}`, { method: "PUT", body: { repo_root: repo, library: library || null } })
          done("Saved")
          onSaved()
        } catch (err) {
          failed(err)
        }
      }}
    >
      {!project ? (
        <div className="grid gap-1.5">
          <Label htmlFor="name">Name</Label>
          <Input id="name" required value={name} onChange={(e) => setName(e.target.value)} placeholder="my-game" pattern="[a-z0-9][a-z0-9_\-]*" />
        </div>
      ) : null}
      <div className="grid gap-1.5">
        <Label htmlFor={`${prefix}-repo`}>Game repository</Label>
        <Input id={`${prefix}-repo`} required value={repo} onChange={(e) => setRepo(e.target.value)} placeholder="~/Projects/my-game" className="font-mono text-xs" />
      </div>
      <div className="grid gap-1.5">
        <Label htmlFor={`${prefix}-library`}>Asset library folder (optional)</Label>
        <Input id={`${prefix}-library`} value={library} onChange={(e) => setLibrary(e.target.value)} placeholder={project?.library ?? "Default: <source-assets>/library"} className="font-mono text-xs" />
      </div>
      <Button type="submit" className="w-fit">{project ? "Save" : "Add project"}</Button>
    </form>
  )
}

export default function ProjectSettingsPage() {
  const { data, error, reload } = useStudio<Projects>("/projects")
  const [removing, setRemoving] = React.useState<string | null>(null)
  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <Muted>The game repository is where agents work and where docs and manifests are read from. The asset library works without one.</Muted>
      {data?.projects.map((p) => (
        <Card key={`${p.name}:${p.repo_root}:${p.library}`}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">{p.name} {p.name === data.active ? <Badge variant="outline">Active</Badge> : null}</CardTitle>
            <CardDescription>
              {p.repo_root ? (p.repo_exists ? "" : "That repository folder doesn't exist. ") : "No game repository yet. "}
              Library: {p.library}
            </CardDescription>
            <CardAction className="flex gap-2">
              {p.name !== data.active ? (
                <Button size="sm" variant="outline" onClick={async () => { await studio(`/projects/${p.name}/activate`, { method: "POST" }); window.location.reload() }}>Make active</Button>
              ) : null}
              {p.name !== "default" ? <Button size="sm" variant="destructive" onClick={() => setRemoving(p.name)}>Remove</Button> : null}
            </CardAction>
          </CardHeader>
          <CardContent><ProjectForm project={p} onSaved={reload} /></CardContent>
        </Card>
      ))}
      <Card>
        <CardHeader><CardTitle>Add a project</CardTitle></CardHeader>
        <CardContent><ProjectForm key={data?.projects.length} onSaved={reload} /></CardContent>
      </Card>
      <Confirm
        open={!!removing}
        title={`Remove ${removing}?`}
        description="Apollo forgets the project. No files are touched."
        action="Remove"
        destructive
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await studio(`/projects/${removing}`, { method: "DELETE" })
          reload()
        }}
      />
    </div>
  )
}
