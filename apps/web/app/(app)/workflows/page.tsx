"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { CopyIcon, PlusIcon, Trash2Icon, WorkflowIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import {
  Choice,
  Confirm,
  Muted,
  PageTitle,
  Problem,
} from "@/components/studio/common"
import { ComfyWorkflows } from "@/components/studio/comfy-workflows"
import { NodePacks } from "@/components/studio/node-packs"
import { studio, useStudio } from "@/lib/studio/api"
import { arrange, type Graph, SCHEMA, WORKFLOW_ID } from "@/lib/studio/workflow"

type Saved = { id: string; label: string; nodes: number }

type Template = {
  id: string
  category: string
  title: string
  description: string
}

/** What a new workflow is a copy of: nothing, a template or one of the project's own. */
type From = { template: string } | { saved: string }

const idOf = (name: string) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 55)

export default function WorkflowsPage() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const { data, error, reload } = useStudio<{ workflows: Saved[] }>(
    "/workflows",
    10000
  )
  const { data: library } = useStudio<{ templates: Template[] }>(
    "/workflow-templates"
  )
  const [making, setMaking] = React.useState<From | null>(null)
  const [name, setName] = React.useState("")
  const [deleting, setDeleting] = React.useState<Saved | null>(null)
  const id = idOf(name)
  const templates = library?.templates ?? []

  /** The name, or with a number when a workflow has it already. */
  function free(wanted: string) {
    const taken = new Set(data?.workflows.map((w) => w.id))
    let name = wanted
    for (let n = 2; taken.has(idOf(name)); n++) name = `${wanted} ${n}`
    return name
  }

  function make(from: From, wanted: string) {
    setName(wanted && free(wanted))
    setMaking(from)
  }

  async function graphFrom(from: From): Promise<Graph> {
    if ("saved" in from)
      return (await studio<{ workflow: Graph }>(`/workflows/${from.saved}`))
        .workflow
    if (!from.template)
      return { schema: SCHEMA, id, version: 1, nodes: [], edges: [] }
    const { workflow } = await studio<{ workflow: Graph }>(
      `/workflow-templates/${from.template}`
    )
    // A template comes in one row, too long to read.
    return arrange(workflow)
  }

  async function create() {
    const graph = await graphFrom(making!)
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
        <Button onClick={() => make({ template: "" }, "")}>
          <PlusIcon data-icon="inline-start" /> {t("workflows.new")}
        </Button>
      </PageTitle>
      <Problem error={error} />
      <h2 className="font-medium">{t("workflows.yours")}</h2>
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
              aria-label={t("workflows.duplicate", { name: w.label })}
              onClick={() =>
                make(
                  { saved: w.id },
                  t("workflows.copyName", { name: w.label })
                )
              }
            >
              <CopyIcon />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              aria-label={t("workflows.delete", { name: w.label })}
              onClick={() => setDeleting(w)}
            >
              <Trash2Icon />
            </Button>
          </CardContent>
        </Card>
      ))}
      <h2 className="font-medium">{t("workflows.library")}</h2>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {templates.map((template) => (
          <Card key={template.id}>
            <CardHeader>
              <CardTitle>{template.title}</CardTitle>
              <CardDescription>{template.description}</CardDescription>
            </CardHeader>
            <CardFooter className="mt-auto justify-between gap-2">
              <Badge variant="secondary">{template.category}</Badge>
              <Button
                variant="outline"
                size="sm"
                aria-label={t("workflows.use", { name: template.title })}
                onClick={() =>
                  make({ template: template.id }, template.title)
                }
              >
                {t("workflows.useAction")}
              </Button>
            </CardFooter>
          </Card>
        ))}
      </div>
      <NodePacks />
      <ComfyWorkflows />
      <Confirm
        open={!!making}
        title={t("workflows.new")}
        description={t("workflows.newDescription")}
        action={t("workflows.create")}
        disabled={!WORKFLOW_ID.test(id)}
        onConfirm={create}
        onClose={() => setMaking(null)}
      >
        <div className="grid gap-1.5">
          <Label htmlFor="workflow-name">{t("workflows.name")}</Label>
          <Input
            id="workflow-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        {making && "template" in making ? (
          <div className="grid gap-1.5">
            <Label htmlFor="workflow-start">{t("workflows.startFrom")}</Label>
            <Choice
              id="workflow-start"
              value={making.template}
              choices={[
                { value: "", label: t("workflows.empty") },
                ...templates.map((x) => ({ value: x.id, label: x.title })),
              ]}
              onChange={(template) => setMaking({ template })}
            />
          </div>
        ) : null}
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
