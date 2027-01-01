"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Confirm, done, Muted, Problem } from "@workspace/studio-web/ui"
import { FileDialog } from "@workspace/studio-web/files/file-preview"
import { DecideDialog } from "@/components/studio/gates"
import { RunView } from "@/components/studio/run-view"
import { useGraphHistory } from "@workspace/flow-editor/use-graph-history"
import { WorkflowEditor } from "@workspace/flow-editor/editor"
import { EDITOR_HOST } from "@/components/studio/editor-host"
import { useEditorExtensions } from "@/components/studio/editor-extensions"
import { NodeRunPanel } from "@/components/studio/node-run"
import { WorkflowBatch } from "@/components/studio/workflow-batch"
import { studio, useStudio } from "@workspace/studio-web/api"
import { usePageContext } from "@workspace/studio-web/page-context"
import type { AssetSummary } from "@/lib/studio/types"
import {
  allNodes,
  arrange,
  inputOf,
  type Graph,
  type NodeKinds,
} from "@workspace/flow-editor/model/workflow"
import { withSubgraphs } from "@workspace/flow-editor/model/subgraphs"
import { SaveConflict } from "@/components/studio/workflow-page/save-conflict"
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
  revision,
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
  revision: string
}) {
  const { t } = useTranslation("studio")
  const history = useGraphHistory(initial)
  const { graph } = history
  const {
    address,
    text,
    checked,
    dirty,
    problem,
    outside,
    download,
    save,
    put,
    conflict,
    closeConflict,
    reload,
    overwrite,
  } = useSavedGraph({ initial, revision, first, own, history })
  // The agent beside the editor works on what is drawn here, so that is saved first.
  const target = own ? `asset_id="${own}"` : `workflow_id="${graph.id}"`
  usePageContext(
    t("workflows.context", { name: graph.label ?? graph.id }),
    async () => {
      if (dirty && !(await save())) throw new Error("not saved")
      return {
        name: `@editing/${own || graph.id}`,
        text: `The person has ${own ? `the own workflow of the asset "${own}"` : `the standard workflow "${graph.id}"`} open in the workflow editor. "This workflow" means it. Read it with read_workflow(${target}) and change it with edit_workflow; the editor shows your changes. ${forAsset && !own ? `It was opened from the asset "${forAsset}".` : ""}`,
      }
    }
  )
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
  const extensions = useEditorExtensions()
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
        save={() => save()}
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
      <WorkflowEditor
        history={history}
        kinds={kinds}
        host={{ ...EDITOR_HOST, extensions }}
        runs={runs}
        renderRun={(made, selected) => (
          <NodeRunPanel
            run={made}
            selected={selected}
            live={
              live?.run.status === "running"
                ? { run: live.run, onStop: () => setStopping(true) }
                : undefined
            }
          />
        )}
        onRunTo={
          runnable
            ? (node) => {
                setUntil(node)
                setAsset(shown)
                setRunning(true)
              }
            : undefined
        }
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
        put={put}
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
      <SaveConflict
        open={conflict}
        onClose={closeConflict}
        onReload={reload}
        onOverwrite={overwrite}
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
    revision: string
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
    revision: string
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
      revision={first.revision}
      forAsset={query.get("asset") ?? ""}
      own={own}
    />
  )
}

/** Another workflow in the address opens afresh. */
function ByQuery() {
  const query = useSearchParams()
  return (
    <FromQuery key={["id", "asset", "from"].map((k) => query.get(k)).join()} />
  )
}

export default function WorkflowPage() {
  return (
    <React.Suspense>
      <ByQuery />
    </React.Suspense>
  )
}
