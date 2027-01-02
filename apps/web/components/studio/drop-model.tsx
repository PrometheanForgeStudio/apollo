"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { useRouter } from "next/navigation"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { assetHref, studio } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"
import { MODEL_FILE, uploadModel } from "@workspace/studio-web/upload"
import { done, failed } from "@workspace/studio-web/ui"

/** A model file dropped anywhere becomes a new asset. The file is copied, never moved. */
export function DropModel() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const admin = useAuth().user.is_admin
  const [over, setOver] = React.useState(false)

  React.useEffect(() => {
    if (!admin) return
    async function bring(file: File, beside: File[]) {
      try {
        const path = await uploadModel([file, ...beside])
        const asset = await studio<{ id: string }>("/assets", {
          method: "POST",
          body: {
            name: file.name.replace(MODEL_FILE, "").slice(0, 120) || "model",
          },
        })
        const run = await studio<Run>(`/assets/${asset.id}/run`, {
          method: "POST",
          body: { pipeline: "copy-3d", params: { path, engine: "godot" } },
        })
        done(t("dropModel.bringing", { name: file.name }))
        router.push(assetHref(asset.id, { run: run.id }))
      } catch (e) {
        failed(e)
      }
    }
    // A drop zone of its own (an upload field) keeps what is dropped on it.
    const files = (e: DragEvent) =>
      !e.defaultPrevented && e.dataTransfer?.types.includes("Files")
    const onOver = (e: DragEvent) => {
      if (!files(e)) return
      e.preventDefault()
      setOver(true)
    }
    const onLeave = (e: DragEvent) => {
      if (!e.relatedTarget) setOver(false)
    }
    const onDrop = (e: DragEvent) => {
      setOver(false)
      if (!files(e)) return
      // Without this the browser would open the file in place of the app.
      e.preventDefault()
      const found = [...(e.dataTransfer?.files ?? [])]
      const models = found.filter((f) => MODEL_FILE.test(f.name))
      if (!models.length) {
        failed(new Error(t("dropModel.wrongType")))
        return
      }
      // One model: what else was dropped with it belongs to it.
      const beside =
        models.length === 1 ? found.filter((f) => f !== models[0]) : []
      for (const file of models) void bring(file, beside)
    }
    window.addEventListener("dragover", onOver)
    window.addEventListener("dragleave", onLeave)
    window.addEventListener("drop", onDrop)
    return () => {
      window.removeEventListener("dragover", onOver)
      window.removeEventListener("dragleave", onLeave)
      window.removeEventListener("drop", onDrop)
    }
  }, [router, admin, t])

  return over ? (
    <div className="pointer-events-none fixed inset-3 z-50 flex items-center justify-center rounded-xl border-2 border-dashed border-primary bg-background/80 text-sm">
      {t("dropModel.overlay")}
    </div>
  ) : null
}
