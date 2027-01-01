import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"

import { done, failed } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import type { AssetDetail, Run, VersionRecord } from "@/lib/studio/types"
import { allNodes, type Graph } from "@workspace/flow-editor/model/workflow"

/** What can be asked of the version on screen. */
export function useVersionActions({
  id,
  version,
  asset,
  rec,
  budget,
  setBudget,
  dest,
  setRun,
  setPicked,
  refresh,
}: {
  id: string
  version: string
  asset: AssetDetail | undefined
  rec: VersionRecord | undefined
  budget: string
  setBudget: (budget: string) => void
  dest: string
  setRun: (run: string) => void
  setPicked: (version: string | null) => void
  refresh: () => void
}) {
  const { t } = useTranslation("studio")
  const router = useRouter()

  async function resume() {
    try {
      const started = await studio<Run>(`/assets/${id}/resume`, {
        method: "POST",
        body: { version },
      })
      setRun(started.id)
      done(t("assetViewPage.resuming"))
    } catch (e) {
      failed(e)
    }
  }

  async function rerun(stage: string) {
    const started = await studio<Run>(`/assets/${id}/run`, {
      method: "POST",
      body: {
        pipeline: rec!.pipeline,
        from_version: version,
        from_stage: stage,
        params: budget ? { max_triangles: budget } : {},
      },
    })
    setRun(started.id)
    setBudget("")
  }

  /** Open the asset's workflow in the editor: as it is now, or as an earlier version ran it. */
  function editWorkflow() {
    const query = new URLSearchParams({ asset: id })
    if (version !== asset!.versions_detail.at(-1)?.version)
      query.set("from", version)
    router.push(`/workflows/edit/?${query}`)
  }

  /** The workflow node a stage came from: exporting is one node and three stages. */
  function nodeOf(stage: string) {
    if (!["engine-import", "engine-check", "package"].includes(stage))
      return stage
    return (
      (rec!.workflow &&
        allNodes(rec!.workflow as Graph).find((n) => n.type === "engine.export")?.id) ??
      stage
    )
  }

  async function runTo(stage: string, again: boolean) {
    try {
      const started = await studio<Run>(`/assets/${id}/run`, {
        method: "POST",
        body: {
          pipeline: rec!.pipeline,
          from_version: version,
          params: {},
          [again ? "node" : "until"]: nodeOf(stage),
        },
      })
      setRun(started.id)
    } catch (e) {
      failed(e)
    }
  }

  async function forget(stage: string) {
    try {
      await studio(`/assets/${id}/forget`, {
        method: "POST",
        body: { stage },
      })
      done(t("panels.forgotten"))
      refresh()
    } catch (e) {
      failed(e)
    }
  }

  async function makeCurrent() {
    try {
      const started = await studio<Run>(`/assets/${id}/run`, {
        method: "POST",
        body: {
          pipeline: "copy-3d",
          params: {
            from_asset: id,
            from_version: version,
            engine: asset!.engine,
          },
        },
      })
      setRun(started.id)
      setPicked(null)
      done(t("assetViewPage.copying", { version }))
    } catch (e) {
      failed(e)
    }
  }

  async function disclose() {
    try {
      await studio(`/assets/${id}/disclosure`, {
        method: "POST",
        body: { version, to: dest },
      })
      done(t("assetViewPage.reportWritten"), dest)
    } catch (e) {
      failed(e)
    }
  }

  return { resume, rerun, editWorkflow, runTo, forget, makeCurrent, disclose }
}
