import * as React from "react"
import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"

import { done, failed } from "@/components/studio/common"
import type { Meant } from "@/components/studio/meant"
import { studio } from "@/lib/studio/api"
import type { Run } from "@/lib/studio/types"
import { arrange, type Graph, type NodeKinds } from "@/lib/studio/workflow"
import type { Choosing } from "./types"
import { filled } from "./workflow-inputs"

/** Make the asset and its workflow, then run it, open it or hand it to the assistant. */
export function useAssetCreation({
  reviseId,
  choice,
  name,
  category,
  engine,
  brief,
  meant,
  picture,
  asDefault,
  remote,
  graph,
  types,
  values,
}: {
  reviseId: string | null
  choice: Choosing | null
  name: string
  category: string
  engine: string
  brief: string
  meant: Meant
  picture: File | null
  asDefault: boolean
  remote: boolean
  graph: Graph | undefined
  types: { types: NodeKinds } | undefined
  values: Record<string, string>
}) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const [busy, setBusy] = React.useState(false)
  // An asset whose creation worked but whose run didn't: don't create it twice.
  const [created, setCreated] = React.useState<string | null>(null)

  /** The asset, made once, with what it is for and the picture it should look like. */
  async function makeAsset() {
    if (created) return created
    const record = await studio<{ id: string }>("/assets", {
      method: "POST",
      body: { name, category, engine, brief },
    })
    setCreated(record.id)
    const set = Object.fromEntries(Object.entries(meant).filter(([, v]) => v))
    if (Object.keys(set).length)
      await studio(`/assets/${record.id}/details`, { method: "PUT", body: set })
    if (asDefault)
      await studio("/asset-defaults", {
        method: "PUT",
        body: {
          target: meant.target ?? "",
          tier: meant.tier ?? "",
          style: meant.style ?? "",
        },
      })
    if (picture) {
      const { path } = await studio<{ path: string }>(
        `/uploads?name=${encodeURIComponent(picture.name)}`,
        { method: "PUT", file: picture }
      )
      await studio(`/assets/${record.id}/reference`, {
        method: "PUT",
        body: { path },
      })
    }
    return record.id
  }

  /** The graph becomes the asset's own workflow: changing it changes no other asset's. */
  async function keepOn(id: string) {
    const source =
      choice && choice !== "assistant" && "template" in choice
        ? arrange(graph!) // a template comes in one row, too long to read
        : graph!
    await studio(`/assets/${id}/workflow`, {
      method: "PUT",
      body: { workflow: filled(source, types!.types, values) },
    })
  }

  async function ask() {
    setBusy(true)
    try {
      const id = await makeAsset()
      const words = [
        brief,
        picture
          ? "It has a reference picture: look at it with view_reference."
          : "",
      ]
        .filter(Boolean)
        .join(" ")
      router.push(
        `/assistant/?ask=${encodeURIComponent(`Make the model for the asset ${id} (${name}). Read the create-asset skill first. ${words}`.trim())}`
      )
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  async function start(run: boolean) {
    setBusy(true)
    try {
      const id = reviseId ?? (await makeAsset())
      await keepOn(id)
      const query = new URLSearchParams({ asset: id })
      if (run) {
        const started = await studio<Run>(`/assets/${id}/workflow/run`, {
          method: "POST",
          body: { inputs: values, allow_remote: remote },
        })
        query.set("run", started.id)
        done(
          started.status === "queued"
            ? t("newAssetPage.queued")
            : t("newAssetPage.started")
        )
      }
      router.push(`/workflows/edit/?${query}`)
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  return { busy, ask, start }
}
