"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Confirm, done, Muted, Problem } from "@/components/studio/common"
import { FileDialog } from "@/components/studio/file-preview"
import { DecideDialog } from "@/components/studio/gates"
import { RunView } from "@/components/studio/run-view"
import { useHistory } from "@/components/studio/editor/use-history"
import { WorkflowEditor } from "@/components/studio/workflow-editor"
import { WorkflowBatch } from "@/components/studio/workflow-batch"
import { CanvasContext } from "@/components/studio/workflow-node"
import { studio, useStudio } from "@/lib/studio/api"
import type { AssetSummary } from "@/lib/studio/types"
import {
  allNodes,
  arrange,
  inputOf,
  type Graph,
  type NodeKinds,
} from "@/lib/studio/workflow"
import { withSubgraphs } from "@/lib/studio/subgraphs"
import { RunConfirm } from "@/components/studio/workflow-page/run-confirm"
import { SaveStandardConfirm } from "@/components/studio/workflow-page/save-standard-confirm"
import { ShownAsset } from "@/components/studio/workflow-page/shown-asset"
import { useSavedGraph } from "@/components/studio/workflow-page/use-saved-graph"
import { useShownRun } from "@/components/studio/workflow-page/use-shown-run"
import { WorkflowHeader } from "@/components/studio/workflow-page/workflow-header"

function Editing({
  initial,
  kinds,
  problem: first,
  forAsset,
  own,
}: {
  /** The asset whose own workflow this is. Empty for a standard one. */
  own: string
  /** The asset it was opened from, which a run makes a version of unless another is picked. */
  forAsset: string
  initial: Graph
  kinds: NodeKinds
  problem: string | null
}) {
  const { t } = useTranslation("studio")
  const history = useHistory(initial)
  const { graph } = history
  const {
    address,
    text,
    setSaved,
    checked,
    dirty,
    problem,
    outside,
    download,
    save,
  } = useSavedGraph({ initial, first, own, history })
  const [naming, setNaming] = React.useState<string | null>(null)
  const [running, setRunning] = React.useState(false)
  const [asset, setAsset] = React.useState(forAsset)
  const [given, setGiven] = React.useState<Record<string, string>>({})
  const { data: assets } = useStudio<{ assets: AssetSummary[] }>("/assets")
  const {
    shown,
    show,
    setSince,
    setStarted,
    run,
    setRun,
    opened,
    setOpened,
    gate,
    setGate,
    last,
    going,
    live,
    runs,
  } = useShownRun(graph, own)
  const [batch, setBatch] = React.useState(false)
  const [until, setUntil] = React.useState("")
  const [stopping, setStopping] = React.useState(false)
  // An input that feeds a setting of several lines is typed in a box that keeps them.
  const several = (input: string) => {
    const all = withSubgraphs(kinds, graph)
    return allNodes(graph).some((n) =>
      Object.entries(n.params ?? {}).some(
        ([name, value]) =>
          inputOf(value) === input && all[n.type]?.params[name]?.lines
      )
    )
  }
  // What runs is the saved file, and only a whole graph runs. An asset's own is saved by the run.
  const runnable = (!!own || !dirty) && !problem && text === checked.text

  return (
    <div className="grid gap-4">
      <WorkflowHeader
        graph={graph}
        own={own}
        dirty={dirty}
        runnable={runnable}
        download={download}
        save={save}
        onSaveStandard={() => setNaming(graph.label ?? "")}
        onBatch={() => setBatch(true)}
      />
      {problem ? (
        <Problem error={problem} />
      ) : dirty ? (
        <Muted>{t("workflows.unsaved")}</Muted>
      ) : null}
      {outside ? <Muted>{t("workflows.changedOutside")}</Muted> : null}
      {!own ? (
        <ShownAsset
          shown={shown}
          assets={assets}
          last={last}
          pick={(id) => {
            setSince(0)
            setRun("")
            show(id)
          }}
        />
      ) : last.loaded && !last.version ? (
        <Muted>{t("workflows.noRun")}</Muted>
      ) : null}
      <CanvasContext.Provider
        value={{
          onRunTo: runnable
            ? (node) => {
                setUntil(node)
                setAsset(shown)
                setRunning(true)
              }
            : undefined,
          live:
            live?.run.status === "running"
              ? { run: live.run, onStop: () => setStopping(true) }
              : undefined,
        }}
      >
        <WorkflowEditor
          history={history}
          kinds={kinds}
          runs={runs}
          onRun={
            runnable
              ? () => {
                  setUntil("")
                  setAsset(shown)
                  setRunning(true)
                }
              : undefined
          }
        />
      </CanvasContext.Provider>
      <Confirm
        open={stopping}
        title={t("runView.stopTitle")}
        description={t("runView.stopDescription")}
        action={t("runView.stopAction")}
        destructive
        onClose={() => setStopping(false)}
        onConfirm={async () => {
          await studio(`/runs/${going}/cancel`, { method: "POST" })
          done(t("runView.stopping"))
        }}
      />
      <WorkflowBatch
        graph={graph}
        several={several}
        open={batch}
        onClose={() => setBatch(false)}
      />
      {run ? (
        <RunView key={run} id={run} compact onFinished={last.refresh} />
      ) : null}
      <FileDialog file={opened} onClose={() => setOpened(null)} />
      <DecideDialog
        gate={gate}
        onClose={() => setGate(null)}
        onDecided={(next) => {
          if (next) setRun(next.id)
          last.refresh()
        }}
      />
      <RunConfirm
        running={running}
        until={until}
        graph={graph}
        own={own}
        address={address}
        text={text}
        setSaved={setSaved}
        asset={asset}
        setAsset={setAsset}
        assets={assets}
        given={given}
        setGiven={setGiven}
        several={several}
        setSince={setSince}
        setRun={setRun}
        setStarted={setStarted}
        show={show}
        onClose={() => setRunning(false)}
      />
      <SaveStandardConfirm
        graph={graph}
        naming={naming}
        setNaming={setNaming}
      />
    </div>
  )
}

function FromQuery() {
  const query = useSearchParams()
  const id = query.get("id")
  // With no `id`, it is the asset's own workflow, or the one a version of it ran.
  const own = id ? "" : (query.get("asset") ?? "")
  const from = query.get("from")
  const { data: saved, error } = useStudio<{
    workflow: Graph
    problem: string | null
  }>(
    id
      ? `/workflows/${encodeURIComponent(id)}`
      : own
        ? `/assets/${encodeURIComponent(own)}/workflow${from ? `?version=${encodeURIComponent(from)}` : ""}`
        : null
  )
  const { data: types } = useStudio<{ types: NodeKinds }>("/workflow-types")
  // Loaded once: what is being edited is not replaced under the person's hands.
  const [first, setFirst] = React.useState<{
    workflow: Graph
    problem: string | null
  }>()
  if (saved && !first) {
    const placed = saved.workflow.nodes.every((n) => n.position)
    setFirst({
      ...saved,
      workflow: placed ? saved.workflow : arrange(saved.workflow),
    })
  }
  if (!first || !types) return <Problem error={error} />
  return (
    <Editing
      key={first.workflow.id}
      initial={first.workflow}
      kinds={types.types}
      problem={first.problem}
      forAsset={query.get("asset") ?? ""}
      own={own}
    />
  )
}

export default function WorkflowPage() {
  return (
    <React.Suspense>
      <FromQuery />
    </React.Suspense>
  )
}
