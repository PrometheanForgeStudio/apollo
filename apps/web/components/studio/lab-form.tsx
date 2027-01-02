"use client"

import * as React from "react"
import Link from "next/link"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"

import { failed, Problem } from "@workspace/studio-web/ui"
import { assetHref, runHref, studio, useStudio } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"
import { uploadModel } from "@/lib/studio/upload"
import { allNodes, type Graph, layoutTemplate } from "@workspace/flow-editor/model/workflow"

export type LabTemplate = {
  id: string
  category: string
  title: string
  description: string
  /** Where its graph is read from, when it is not a template. */
  from?: string
}

/** What the file picker offers for a node that reads a file. */
const ACCEPTS: Record<string, string> = {
  "file.picture": "image/*",
  "file.audio": "audio/*",
  "file.video": "video/*",
  "file.mesh": ".glb,.gltf,.fbx,.obj,.stl,.blend,.bin,.mtl,image/*",
}

/** The kind of file an input is for, when a node reads it as a path. */
function fileOf(graph: Graph, input: string): string | undefined {
  const node = allNodes(graph).find((n) => {
    const path = n.params?.path as { input?: string } | undefined
    return n.type.startsWith("file.") && path?.input === input
  })
  return node && (ACCEPTS[node.type] ?? "")
}

/** A guided template's questions, and the one button that makes an asset from the answers. */
export function LabForm({ template }: { template: LabTemplate }) {
  const { t } = useTranslation("studio")
  const { data, error } = useStudio<{ workflow: Graph }>(
    template.from ?? `/workflow-templates/${template.id}`
  )
  const [name, setName] = React.useState(template.title)
  const [texts, setTexts] = React.useState<Record<string, string>>({})
  const [files, setFiles] = React.useState<Record<string, File[]>>({})
  const [busy, setBusy] = React.useState(false)
  const [made, setMade] = React.useState<{ asset: string; run: string }>()
  const graph = data?.workflow
  const inputs = Object.entries(graph?.inputs ?? {})
  const ready =
    !!graph &&
    !!name.trim() &&
    inputs.every(
      ([key, spec]) =>
        spec.default !== undefined ||
        (fileOf(graph, key) === undefined ? texts[key] : files[key]?.length)
    )

  async function make(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    try {
      const given: Record<string, string> = { ...texts }
      for (const [key, chosen] of Object.entries(files))
        given[key] = await uploadModel(chosen)
      const asset = await studio<{ id: string }>("/assets", {
        method: "POST",
        body: { name: name.trim(), category: template.category },
      })
      await studio(`/assets/${asset.id}/workflow`, {
        method: "PUT",
        body: { workflow: layoutTemplate(graph!) },
      })
      const run = await studio<Run>(`/assets/${asset.id}/workflow/run`, {
        method: "POST",
        body: { inputs: given },
      })
      setMade({ asset: asset.id, run: run.id })
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  if (made)
    return (
      <div className="grid gap-3">
        <p role="status">{t("labs.started")}</p>
        <Button render={<Link href={runHref(made.run)} />} nativeButton={false}>
          {t("labs.watch")}
        </Button>
        <Button
          variant="outline"
          render={<Link href={assetHref(made.asset)} />}
          nativeButton={false}
        >
          {t("labs.result")}
        </Button>
      </div>
    )

  return (
    <form className="grid gap-4" onSubmit={make}>
      <Problem error={error} />
      {inputs.map(([key, spec]) => {
        const id = `lab-${key}`
        const accept = fileOf(graph!, key)
        return (
          <div key={key} className="grid gap-1.5">
            <Label htmlFor={id}>{spec.title ?? key}</Label>
            {accept === undefined ? (
              <Textarea
                id={id}
                value={texts[key] ?? ""}
                placeholder={String(spec.default ?? "")}
                onChange={(e) => setTexts({ ...texts, [key]: e.target.value })}
              />
            ) : (
              <Input
                id={id}
                type="file"
                accept={accept || undefined}
                multiple={accept.startsWith(".glb")}
                onChange={(e) =>
                  setFiles({
                    ...files,
                    [key]: Array.from(e.target.files ?? []),
                  })
                }
              />
            )}
          </div>
        )
      })}
      <div className="grid gap-1.5">
        <Label htmlFor="lab-name">{t("labs.name")}</Label>
        <Input
          id="lab-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </div>
      <Button type="submit" size="lg" disabled={!ready || busy}>
        {busy ? t("labs.starting") : t("labs.make")}
      </Button>
    </form>
  )
}
