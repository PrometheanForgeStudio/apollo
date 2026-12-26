"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { ImportIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { formatBytes } from "@/lib/format"
import { assetHref, studio, useStudio } from "@/lib/studio/api"
import { Muted, Problem, failed } from "./common"

/** Make assets from model files the project folder already has. */
export function ProjectModels() {
  const router = useRouter()
  const [open, setOpen] = React.useState(false)
  const [busy, setBusy] = React.useState(false)
  const { data, error } = useStudio<{ path: string; bytes: number }[]>(
    open ? "/project-models" : null
  )

  async function add(path: string) {
    setBusy(true)
    try {
      const name = path
        .split("/")
        .pop()!
        .replace(/\.(glb|gltf|fbx|obj|stl|blend)$/i, "")
      const made = await studio<{ asset_id: string; run_id: string }>(
        "/project-models",
        { method: "POST", body: { path, name } }
      )
      router.push(assetHref(made.asset_id, { run: made.run_id }))
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <ImportIcon data-icon="inline-start" /> From this project
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Models in this project</DialogTitle>
            <DialogDescription>
              The file is copied into a new asset; the original stays where it
              is. Its rights are recorded as unknown.
            </DialogDescription>
          </DialogHeader>
          <Problem error={error} />
          {data?.length === 0 ? (
            <Muted>No model files outside Apollo’s own folder.</Muted>
          ) : null}
          <div className="grid max-h-96 gap-1 overflow-y-auto">
            {data?.map((model) => (
              <div
                key={model.path}
                className="flex items-center justify-between gap-2"
              >
                <span className="truncate font-mono text-xs">{model.path}</span>
                <Button
                  size="xs"
                  variant="outline"
                  disabled={busy}
                  onClick={() => add(model.path)}
                >
                  Add · {formatBytes(model.bytes)}
                </Button>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
