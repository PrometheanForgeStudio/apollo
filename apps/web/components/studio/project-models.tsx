"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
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

import { formatBytes } from "@workspace/app-shell/lib/format"
import { assetHref, studio, useStudio } from "@workspace/studio-web/api"
import { Muted, Problem, failed } from "@workspace/studio-web/ui"

/** Make assets from model files the project folder already has. */
export function ProjectModels() {
  const { t } = useTranslation("studio")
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
        <ImportIcon data-icon="inline-start" /> {t("projectModels.open")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{t("projectModels.title")}</DialogTitle>
            <DialogDescription>
              {t("projectModels.description")}
            </DialogDescription>
          </DialogHeader>
          <Problem error={error} />
          {data?.length === 0 ? (
            <Muted>{t("projectModels.empty")}</Muted>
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
                  {t("projectModels.add", { size: formatBytes(model.bytes) })}
                </Button>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
