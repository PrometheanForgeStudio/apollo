import type * as React from "react"
import { useTranslation } from "react-i18next"
import type { ReactFlowInstance } from "@xyflow/react"

import { done, failed } from "@/components/studio/common"
import { MODEL_FILE, uploadModel } from "@/lib/studio/upload"
import {
  addNode,
  arrange,
  change,
  type Graph,
  SCHEMA,
} from "@/lib/studio/workflow"
import type { Commit } from "./node-settings"

const PICTURE = /\.(png|jpe?g|webp|exr)$/i
const MOTION = /\.bvh$/i
const VIDEO = /\.(mp4|mov|webm)$/i
const SOUND = /\.(wav|ogg|mp3|flac)$/i
const DOCUMENT = /\.(pdf|md|txt)$/i

/** The node that reads a dropped file, by its name. */
const reader = (name: string) =>
  PICTURE.test(name)
    ? "file.picture"
    : SOUND.test(name)
      ? "file.audio"
      : VIDEO.test(name)
        ? "file.video"
        : MOTION.test(name)
          ? "file.motion"
          : DOCUMENT.test(name)
            ? "file.document"
            : MODEL_FILE.test(name)
              ? "file.mesh"
              : null

/** Drag a workflow in to open it here, or a picture, sound, document or model to read it. */
export function useFileDrop(
  graph: Graph,
  commit: Commit,
  flow: React.RefObject<Pick<ReactFlowInstance, "screenToFlowPosition"> | null>
) {
  const { t } = useTranslation("studio")

  async function open(file: File) {
    const data = JSON.parse(await file.text()) as Graph
    if (data.schema !== SCHEMA || !Array.isArray(data.nodes))
      throw new Error(t("workflows.notWorkflow"))
    // It stays this workflow: only what is in it changes, and undo brings the old back.
    const next = data.nodes.every((n) => n.position) ? data : arrange(data)
    commit((g) => ({ ...next, id: g.id }))
  }

  async function read(files: File[], at: { x: number; y: number }) {
    const main = files.find((f) => MODEL_FILE.test(f.name)) ?? files[0]!
    if (/\.json$/i.test(main.name)) return open(main)
    const type = reader(main.name)
    if (!type) throw new Error(t("workflows.cannotDrop", { name: main.name }))
    const path = await uploadModel(files)
    commit((g) => {
      const [next, id] = addNode(g, type)
      return change(next, id, {
        params: { path },
        position: { x: Math.round(at.x), y: Math.round(at.y) },
      })
    })
    done(t("workflows.added", { name: main.name }))
  }

  return {
    onDragOver: (e: React.DragEvent) => {
      if (!e.dataTransfer.types.includes("Files")) return
      e.preventDefault()
      e.dataTransfer.dropEffect = "copy"
    },
    onDrop: (e: React.DragEvent) => {
      const files = [...e.dataTransfer.files]
      if (!files.length) return
      e.preventDefault()
      const at = flow.current?.screenToFlowPosition({
        x: e.clientX,
        y: e.clientY,
      })
      read(files, at ?? { x: 0, y: graph.nodes.length * 40 }).catch(failed)
    },
  }
}
