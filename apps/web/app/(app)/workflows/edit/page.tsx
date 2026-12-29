"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import {
  CopyPlusIcon,
  DownloadIcon,
  ListPlusIcon,
  SaveIcon,
  SparklesIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"

import { openAssistant } from "@/components/assistant/panel"
import { useAuth } from "@/components/auth-provider"
import {
  Choice,
  Confirm,
  done,
  failed,
  Muted,
  PageTitle,
  Problem,
} from "@/components/studio/common"
import { FileDialog, type Shown } from "@/components/studio/file-preview"
import { DecideDialog, type Deciding } from "@/components/studio/gates"
import { RunView } from "@/components/studio/run-view"
import { useHistory, WorkflowEditor } from "@/components/studio/workflow-editor"
import { WorkflowBatch } from "@/components/studio/workflow-batch"
import { CanvasContext } from "@/components/studio/workflow-node"
import { useWorkflowRun } from "@/components/studio/workflow-run"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import type { AssetDetail, AssetSummary, Run } from "@/lib/studio/types"
import {
  arrange,
  inputOf,
  standard,
  WORKFLOW_ID,
  type Graph,
  type NodeKinds,
} from "@/lib/studio/workflow"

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
  const router = useRouter()
  const history = useHistory(initial)
  const { graph } = history
  const address = own ? `/assets/${own}/workflow` : null
  const [naming, setNaming] = React.useState<string | null>(null)
  const standardId = (naming ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 55)
  const [saved, setSaved] = React.useState(() => JSON.stringify(initial))
  const [checked, setChecked] = React.useState({
    text: saved,
    problem: first,
  })
  const [running, setRunning] = React.useState(false)
  const [asset, setAsset] = React.useState(forAsset)
  const [given, setGiven] = React.useState<Record<string, string>>({})
  const { data: assets } = useStudio<{ assets: AssetSummary[] }>("/assets")
  // The asset whose run is on the canvas, kept in the address so a reload has it.
  const [shown, setShown] = React.useState(
    () => new URLSearchParams(window.location.search).get("asset") ?? ""
  )
  const [since, setSince] = React.useState(0)
  const [started, setStarted] = React.useState(
    () => new URLSearchParams(window.location.search).has("run")
  )
  const [run, setRun] = React.useState(
    () => new URLSearchParams(window.location.search).get("run") ?? ""
  )
  const [opened, setOpened] = React.useState<Shown | null>(null)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  const last = useWorkflowRun(
    graph,
    shown,
    since,
    own && !started
      ? (new URLSearchParams(window.location.search).get("from") ?? "")
      : undefined
  )
  const { user } = useAuth()
  const [batch, setBatch] = React.useState(false)
  const [until, setUntil] = React.useState("")
  const [stopping, setStopping] = React.useState(false)
  // A reload forgets which run was started here: the queue still knows.
  const { data: queue } = useStudio<Run[]>(shown ? "/runs" : null, 3000)
  // Any run on this asset: the one that goes on after a gate names no workflow. Only a node that the
  // shown version says is running takes it.
  const going =
    queue?.find(
      (r) =>
        (r.status === "running" || r.status === "queued") &&
        r.args.includes(shown)
    )?.id ?? run
  const { data: live } = useStudio<{ run: Run }>(
    going ? `/runs/${going}` : null,
    2000
  )

  function show(id: string) {
    setShown(id)
    const url = new URL(window.location.href)
    if (id) url.searchParams.set("asset", id)
    else url.searchParams.delete("asset")
    window.history.replaceState(null, "", url)
  }

  const runs = Object.fromEntries(
    Object.entries(last.nodes).map(([node, result]) => [
      node,
      {
        ...result,
        asset: shown,
        version: last.version,
        onOpen: (path: string) =>
          setOpened({
            name: path,
            url: versionUrl(shown, last.version, path),
          }),
        onDecide: (stage: string, approve: boolean) =>
          setGate({ asset: shown, version: last.version, stage, approve }),
        onRead: () => router.push(assetHref(shown, { v: last.version })),
      },
    ])
  )
  const text = JSON.stringify(graph)
  const dirty = text !== saved
  const problem = checked.problem
  const inputs = Object.entries(graph.inputs ?? {})
  // An input that feeds a setting of several lines is typed in a box that keeps them.
  const several = (input: string) =>
    graph.nodes.some((n) =>
      Object.entries(n.params ?? {}).some(
        ([name, value]) =>
          inputOf(value) === input && kinds[n.type]?.params[name]?.lines
      )
    )

  // Say what is wrong while it is edited, once the changes pause.
  React.useEffect(() => {
    if (text === checked.text) return
    const timer = setTimeout(async () => {
      try {
        const { problem } = await studio<{ problem: string | null }>(
          "/workflow-check",
          { method: "POST", body: { workflow: JSON.parse(text) } }
        )
        setChecked({ text, problem })
      } catch (e) {
        failed(e)
      }
    }, 500)
    return () => clearTimeout(timer)
  }, [text, checked.text])

  React.useEffect(() => {
    if (!dirty) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])

  // Saved by someone else, an agent say: take it, unless that would lose an edit made here.
  const { data: listing } = useStudio<{
    workflows: { id: string; updated: number }[]
  }>("/workflows", 3000)
  const updated = own
    ? undefined
    : listing?.workflows.find((w) => w.id === graph.id)?.updated
  const [outside, setOutside] = React.useState(false)
  const take = React.useEffectEvent(async () => {
    try {
      const { workflow, problem } = await studio<{
        workflow: Graph
        problem: string | null
      }>(`/workflows/${graph.id}`)
      const next = workflow.nodes.every((n) => n.position)
        ? workflow
        : arrange(workflow)
      const theirs = JSON.stringify(next)
      if (theirs === saved) return
      if (dirty) return setOutside(true)
      history.commit(() => next)
      setSaved(theirs)
      setChecked({ text: theirs, problem })
      done(t("workflows.reloaded"))
    } catch (e) {
      failed(e)
    }
  })
  React.useEffect(() => {
    if (updated) void take()
  }, [updated])

  function download() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(graph, null, 2) + "\n"], {
        type: "application/json",
      })
    )
    const link = document.createElement("a")
    link.href = url
    link.download = `${graph.id}.workflow.json`
    link.click()
    URL.revokeObjectURL(url)
  }
  // What runs is the saved file, and only a whole graph runs. An asset's own is saved by the run.
  const runnable = (!!own || !dirty) && !problem && text === checked.text

  async function save() {
    try {
      const { problem } = await studio<{ problem: string | null }>(
        address ?? `/workflows/${graph.id}`,
        { method: "PUT", body: { workflow: graph } }
      )
      setSaved(text)
      setOutside(false)
      setChecked({ text, problem })
      done(t("workflows.saved"))
    } catch (e) {
      failed(e)
    }
  }

  return (
    <div className="grid gap-4">
      <PageTitle title={graph.label ?? graph.id} description={graph.id}>
        <Button
          variant="outline"
          render={<Link href={own ? assetHref(own) : "/workflows/"} />}
          nativeButton={false}
        >
          {own ? t("workflows.openAsset") : t("workflows.all")}
        </Button>
        {/* The assistant saves standard workflows only. */}
        {user.is_admin && !own ? (
          <Button variant="outline" onClick={openAssistant}>
            <SparklesIcon data-icon="inline-start" />{" "}
            {t("workflows.askAssistant")}
          </Button>
        ) : null}
        <Button variant="outline" onClick={download}>
          <DownloadIcon data-icon="inline-start" /> {t("workflows.export")}
        </Button>
        {own ? (
          <Button
            variant="outline"
            onClick={() => setNaming(graph.label ?? "")}
          >
            <CopyPlusIcon data-icon="inline-start" />{" "}
            {t("workflows.saveStandard")}
          </Button>
        ) : (
          <Button
            variant="outline"
            onClick={() => setBatch(true)}
            disabled={!runnable}
          >
            <ListPlusIcon data-icon="inline-start" /> {t("workflows.batch")}
          </Button>
        )}
        <Button variant="outline" onClick={save} disabled={!dirty}>
          <SaveIcon data-icon="inline-start" /> {t("workflows.save")}
        </Button>
      </PageTitle>
      {problem ? (
        <Problem error={problem} />
      ) : dirty ? (
        <Muted>{t("workflows.unsaved")}</Muted>
      ) : null}
      {outside ? <Muted>{t("workflows.changedOutside")}</Muted> : null}
      {!own ? (
        <div className="flex flex-wrap items-center gap-2">
          <Label htmlFor="shown-asset">{t("workflows.showRun")}</Label>
          <div className="w-56">
            <Choice
              id="shown-asset"
              value={shown}
              choices={[
                { value: "", label: "—" },
                ...(assets?.assets ?? []).map((a) => ({
                  value: a.id,
                  label: a.name,
                })),
              ]}
              onChange={(id) => {
                setSince(0)
                setRun("")
                show(id)
              }}
            />
          </div>
          {shown ? (
            <Button
              size="sm"
              variant="ghost"
              nativeButton={false}
              render={<Link href={assetHref(shown, { v: last.version })} />}
            >
              {t("workflows.openAsset")}
            </Button>
          ) : null}
          {shown && last.loaded && !last.version ? (
            <Muted>{t("workflows.noRun")}</Muted>
          ) : null}
        </div>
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
            await studio(address, { method: "PUT", body: { workflow: graph } })
            setSaved(text)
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
        onClose={() => setRunning(false)}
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
      <Confirm
        open={naming !== null}
        title={t("workflows.saveStandard")}
        description={t("workflows.saveStandardDescription")}
        action={t("workflows.create")}
        disabled={!WORKFLOW_ID.test(standardId)}
        onConfirm={async () => {
          await studio(`/workflows/${standardId}`, {
            method: "PUT",
            body: {
              workflow: {
                ...standard(graph),
                id: standardId,
                label: naming,
              },
              new: true,
            },
          })
          done(t("workflows.saved"))
        }}
        onClose={() => setNaming(null)}
      >
        <div className="grid gap-1.5">
          <Label htmlFor="standard-name">{t("workflows.name")}</Label>
          <Input
            id="standard-name"
            value={naming ?? ""}
            onChange={(e) => setNaming(e.target.value)}
          />
        </div>
      </Confirm>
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
