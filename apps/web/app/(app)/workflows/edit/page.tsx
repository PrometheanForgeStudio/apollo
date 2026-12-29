"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { SaveIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"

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
import { useWorkflowRun } from "@/components/studio/workflow-run"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import type { AssetDetail, AssetSummary, Run } from "@/lib/studio/types"
import {
  arrange,
  inputOf,
  type Graph,
  type NodeKinds,
} from "@/lib/studio/workflow"

function Editing({
  initial,
  kinds,
  problem: first,
}: {
  initial: Graph
  kinds: NodeKinds
  problem: string | null
}) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const history = useHistory(initial)
  const { graph } = history
  const [saved, setSaved] = React.useState(() => JSON.stringify(initial))
  const [checked, setChecked] = React.useState({
    text: saved,
    problem: first,
  })
  const [running, setRunning] = React.useState(false)
  const [asset, setAsset] = React.useState("")
  const [given, setGiven] = React.useState<Record<string, string>>({})
  const { data: assets } = useStudio<{ assets: AssetSummary[] }>("/assets")
  // The asset whose run is on the canvas, kept in the address so a reload has it.
  const [shown, setShown] = React.useState(
    () => new URLSearchParams(window.location.search).get("asset") ?? ""
  )
  const [since, setSince] = React.useState(0)
  const [run, setRun] = React.useState("")
  const [opened, setOpened] = React.useState<Shown | null>(null)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  const last = useWorkflowRun(graph, shown, since)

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

  async function save() {
    try {
      const { problem } = await studio<{ problem: string | null }>(
        `/workflows/${graph.id}`,
        { method: "PUT", body: { workflow: graph } }
      )
      setSaved(text)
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
          render={<Link href="/workflows/" />}
          nativeButton={false}
        >
          {t("workflows.all")}
        </Button>
        <Button variant="outline" onClick={save} disabled={!dirty}>
          <SaveIcon data-icon="inline-start" /> {t("workflows.save")}
        </Button>
      </PageTitle>
      {problem ? (
        <Problem error={problem} />
      ) : dirty ? (
        <Muted>{t("workflows.unsaved")}</Muted>
      ) : null}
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
      {/* What runs is the saved file, and only a whole graph runs. */}
      <WorkflowEditor
        history={history}
        kinds={kinds}
        runs={runs}
        onRun={
          dirty || problem || text !== checked.text
            ? undefined
            : () => {
                setAsset(shown)
                setRunning(true)
              }
        }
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
        description={t("workflows.runDescription")}
        action={t("workflows.run")}
        disabled={
          !asset ||
          inputs.some(
            ([name, spec]) => spec.default === undefined && !given[name]
          )
        }
        onConfirm={async () => {
          const before = await studio<AssetDetail>(`/assets/${asset}`)
          const started = await studio<Run>(`/workflows/${graph.id}/run`, {
            method: "POST",
            body: { asset_id: asset, inputs: given },
          })
          setSince(
            before.versions_detail.filter(
              (v) => v.pipeline === `workflow-${graph.id}`
            ).length
          )
          setRun(started.id)
          show(asset)
        }}
        onClose={() => setRunning(false)}
      >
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
    </div>
  )
}

function FromQuery() {
  const id = useSearchParams().get("id")
  const { data: saved, error } = useStudio<{
    workflow: Graph
    problem: string | null
  }>(id ? `/workflows/${encodeURIComponent(id)}` : null)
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
