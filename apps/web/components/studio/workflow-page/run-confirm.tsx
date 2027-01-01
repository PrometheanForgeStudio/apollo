"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"
import { Choice, Confirm } from "@workspace/studio-web/ui"
import { studio, StudioError } from "@workspace/studio-web/api"
import type { AssetDetail, AssetSummary, Run } from "@/lib/studio/types"
import { type Graph } from "@workspace/flow-editor/model/workflow"

export function RunConfirm({
  running,
  until,
  graph,
  own,
  address,
  put,
  asset,
  setAsset,
  assets,
  given,
  setGiven,
  several,
  setSince,
  setRun,
  setStarted,
  show,
  onClose,
}: {
  running: boolean
  /** The node to stop at, or empty for all of them. */
  until: string
  graph: Graph
  own: string
  address: string | null
  /** Saves the graph; throws if it was not saved. */
  put: () => Promise<void>
  asset: string
  setAsset: (asset: string) => void
  assets: { assets: AssetSummary[] } | undefined
  given: Record<string, string>
  setGiven: (given: Record<string, string>) => void
  several: (input: string) => boolean
  setSince: (since: number) => void
  setRun: (run: string) => void
  setStarted: (started: boolean) => void
  show: (asset: string) => void
  onClose: () => void
}) {
  const { t } = useTranslation("studio")
  const inputs = Object.entries(graph.inputs ?? {})
  return (
    <Confirm
      open={running}
      title={t("workflows.run")}
      description={
        until
          ? t("workflows.runToDescription", { node: until })
          : t("workflows.runDescription")
      }
      action={t("workflows.run")}
      disabled={
        !asset ||
        inputs.some(
          ([name, spec]) => spec.default === undefined && !given[name]
        )
      }
      onConfirm={async () => {
        const before = await studio<AssetDetail>(`/assets/${asset}`)
        if (address) {
          try {
            await put()
          } catch (e) {
            // Closed, for the choice between the two graphs; nothing is run.
            if (e instanceof StudioError && e.status === 409) return
            throw e
          }
        }
        const started = await studio<Run>(
          address ? `${address}/run` : `/workflows/${graph.id}/run`,
          {
            method: "POST",
            body: {
              asset_id: asset,
              inputs: given,
              until: until || null,
            },
          }
        )
        setSince(
          before.versions_detail.filter(
            (v) => v.pipeline === `workflow-${graph.id}`
          ).length
        )
        setRun(started.id)
        setStarted(true)
        show(asset)
      }}
      onClose={onClose}
    >
      {!own ? (
        <div className="grid gap-1.5">
          <Label htmlFor="run-asset">{t("workflows.asset")}</Label>
          <Choice
            id="run-asset"
            value={asset}
            choices={(assets?.assets ?? []).map((a) => ({
              value: a.id,
              label: a.name,
            }))}
            onChange={setAsset}
          />
        </div>
      ) : null}
      {inputs.map(([name, spec]) => (
        <div key={name} className="grid gap-1.5">
          <Label htmlFor={`input-${name}`}>{spec.title ?? name}</Label>
          {several(name) ? (
            <Textarea
              id={`input-${name}`}
              className="max-h-64"
              value={given[name] ?? ""}
              placeholder={String(spec.default ?? "")}
              onChange={(e) => setGiven({ ...given, [name]: e.target.value })}
            />
          ) : (
            <Input
              id={`input-${name}`}
              value={given[name] ?? ""}
              placeholder={String(spec.default ?? "")}
              onChange={(e) => setGiven({ ...given, [name]: e.target.value })}
            />
          )}
        </div>
      ))}
    </Confirm>
  )
}
