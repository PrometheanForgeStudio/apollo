"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { PlusIcon, Trash2Icon, WorkflowIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import {
  Choice,
  Confirm,
  Muted,
  PageTitle,
  Problem,
} from "@/components/studio/common"
import { studio, useStudio } from "@/lib/studio/api"
import { arrange, type Graph, SCHEMA, WORKFLOW_ID } from "@/lib/studio/workflow"

type Saved = { id: string; label: string; nodes: number }

/** The built-in pipelines that can be written as a workflow, as the server takes them. */
const TEMPLATES = [
  "prop-3d",
  "prop-3d-from-brief",
  "prop-sheet-3d",
  "character-3d",
  "animate-3d",
  "change-3d",
  "create-3d",
  "finishes-3d",
  "copy-3d",
  "market-3d",
  "sprite-2d",
  "tileset-2d",
  "texture-pbr",
  "music",
  "sfx",
]

export default function WorkflowsPage() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const { data, error, reload } = useStudio<{ workflows: Saved[] }>(
    "/workflows",
    10000
  )
  const [making, setMaking] = React.useState(false)
  const [name, setName] = React.useState("")
  const [start, setStart] = React.useState("")
  const [deleting, setDeleting] = React.useState<Saved | null>(null)
  const id = name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 55)

  async function create() {
    const graph: Graph = start
      ? // A built-in comes in one row, too long to read.
        arrange(
          (await studio<{ workflow: Graph }>(`/workflow-templates/${start}`))
            .workflow
        )
      : { schema: SCHEMA, id, version: 1, nodes: [], edges: [] }
    await studio(`/workflows/${id}`, {
      method: "PUT",
      body: { workflow: { ...graph, id, label: name }, new: true },
    })
    router.push(`/workflows/edit/?id=${id}`)
  }

  return (
    <div className="grid gap-4">
      <PageTitle
        title={t("workflows.heading")}
        description={t("workflows.description")}
      >
        <Button onClick={() => setMaking(true)}>
          <PlusIcon data-icon="inline-start" /> {t("workflows.new")}
        </Button>
      </PageTitle>
      <Problem error={error} />
      {data && !data.workflows.length ? (
        <Muted>{t("workflows.none")}</Muted>
      ) : null}
      {data?.workflows.map((w) => (
        <Card key={w.id}>
          <CardContent className="flex flex-wrap items-center gap-3">
            <WorkflowIcon className="size-4 text-muted-foreground" />
            <Link
              href={`/workflows/edit/?id=${w.id}`}
              className="font-medium hover:underline"
            >
              {w.label}
            </Link>
            <span className="text-xs text-muted-foreground">
              {w.id} · {t("workflows.nodes", { count: w.nodes })}
            </span>
            <Button
              variant="ghost"
              size="icon"
              className="ml-auto"
              aria-label={t("workflows.delete", { name: w.label })}
              onClick={() => setDeleting(w)}
            >
              <Trash2Icon />
            </Button>
          </CardContent>
        </Card>
      ))}
      <Confirm
        open={making}
        title={t("workflows.new")}
        description={t("workflows.newDescription")}
        action={t("workflows.create")}
        disabled={!WORKFLOW_ID.test(id)}
        onConfirm={create}
        onClose={() => setMaking(false)}
      >
        <div className="grid gap-1.5">
          <Label htmlFor="workflow-name">{t("workflows.name")}</Label>
          <Input
            id="workflow-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="workflow-start">{t("workflows.startFrom")}</Label>
          <Choice
            id="workflow-start"
            value={start}
            choices={[
              { value: "", label: t("workflows.empty") },
              ...TEMPLATES.map((id) => ({ value: id, label: id })),
            ]}
            onChange={setStart}
          />
        </div>
      </Confirm>
      <Confirm
        open={!!deleting}
        title={t("workflows.delete", { name: deleting?.label ?? "" })}
        description={t("workflows.deleteDescription")}
        action={t("workflows.deleteAction")}
        destructive
        onConfirm={async () => {
          await studio(`/workflows/${deleting!.id}`, { method: "DELETE" })
          reload()
        }}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}
