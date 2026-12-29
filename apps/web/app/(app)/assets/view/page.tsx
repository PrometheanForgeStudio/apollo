"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import {
  GitBranchIcon,
  RotateCcwIcon,
  Trash2Icon,
  WorkflowIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import { cn } from "@workspace/ui/lib/utils"

import { formatBytes } from "@/lib/format"
import { arrange, type Graph } from "@/lib/studio/workflow"
import { currentLocale } from "@/lib/i18n"
import {
  LevelBadge,
  LicenceBadge,
  StatusBadge,
} from "@/components/studio/badges"
import {
  Choice,
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@/components/studio/common"
import {
  FileDialog,
  FileGrid,
  GlbView,
  type Shown,
} from "@/components/studio/file-preview"
import {
  DecideButtons,
  DecideDialog,
  type Deciding,
} from "@/components/studio/gates"
import { AssetDetails, RunRequest } from "@/components/studio/meant"
import { OutputsPanel } from "@/components/studio/outputs-panel"
import { Variants } from "@/components/studio/variants"
import { LicencePanel, StageTimeline } from "@/components/studio/panels"
import { PipelineCanvas } from "@/components/studio/pipeline-canvas"
import { versionWorkflowId } from "@/components/studio/workflow-run"
import { PublishButton } from "@/components/studio/publish-button"
import { RobloxExport } from "@/components/studio/roblox-export"
import type {
  Comparison,
  Controller,
  Hit,
  Pin,
} from "@workspace/viewer/glb-view"
import { Findings } from "@/components/studio/findings"
import { HistoryFeed } from "@/components/studio/history-feed"
import {
  ChangeNotes,
  ChangeScript,
  type Draft,
} from "@/components/studio/change-notes"
import { RunView } from "@/components/studio/run-view"
import { NeckCut, canRecut } from "@/components/studio/neck-cut"
import { NewSkin, canSkin } from "@/components/studio/new-skin"
import {
  AnimationParts,
  canMakeParts,
} from "@/components/studio/animation-parts"
import { SoundResult, soundsOf } from "@/components/studio/sound-result"
import { SpriteResult, spritesOf } from "@/components/studio/sprite-result"
import { PictureBrush, canBrush } from "@/components/studio/picture-brush"
import { SpotFix, canFix } from "@/components/studio/spot-fix"
import { MoveJoints, canMoveJoints } from "@/components/studio/move-joints"
import { LiveModel } from "@/components/studio/live-model"
import { MarketListing } from "@/components/studio/market"
import { PhonePreview } from "@/components/studio/phone-preview"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import { page, report as tellPage } from "@/lib/studio/page-link"
import type {
  AssetDetail,
  Note,
  PlanRow,
  Run,
  ValidationReport,
  VersionRecord,
} from "@/lib/studio/types"
import { parseServerTime } from "@/lib/time"

const when = (time: string) =>
  parseServerTime(time).toLocaleString(currentLocale())

const mainGlb = (v: VersionRecord | undefined) => {
  const main = v?.main_artifact ? v.artifacts[v.main_artifact] : undefined
  return main?.kind === "mesh.glb" ? main : undefined
}

function Report({
  asset,
  version,
  path,
  absent,
  fix,
  onNoted,
  onStarted,
}: {
  asset: string
  version: string
  path?: string
  absent: string
  fix?: VersionRecord
  onNoted: () => void
  onStarted: (run: string) => void
}) {
  const [report, setReport] = React.useState<{
    path: string
    data: ValidationReport | null
  }>()
  React.useEffect(() => {
    if (!path) return
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? (r.json() as Promise<ValidationReport>) : null))
      .catch(() => null)
      .then((data) => !cancelled && setReport({ path, data }))
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  const shown = path && report?.path === path ? report.data : null
  return shown ? (
    <Findings
      asset={asset}
      version={version}
      report={shown}
      record={fix}
      onNoted={onNoted}
      onStarted={onStarted}
    />
  ) : (
    <Muted>{absent}</Muted>
  )
}

function CompareSide({
  asset,
  versions,
  initial,
}: {
  asset: string
  versions: string[]
  initial: string
}) {
  const { t } = useTranslation("studio")
  const [version, setVersion] = React.useState(initial)
  const { data } = useStudio<VersionRecord>(
    `/assets/${asset}/versions/${version}`
  )
  const glb = mainGlb(data)
  return (
    <div className="grid content-start gap-2">
      <Choice
        value={version}
        choices={versions.map((v) => ({ value: v, label: v }))}
        onChange={setVersion}
      />
      {glb ? (
        <GlbView
          src={versionUrl(asset, version, glb.path)}
          className="aspect-square"
        />
      ) : data && spritesOf(data).length ? (
        <SpriteResult asset={asset} record={data} />
      ) : data && soundsOf(data).length ? (
        <SoundResult asset={asset} record={data} />
      ) : (
        <Muted>
          {data ? t("assetViewPage.noContent") : t("assetViewPage.loading")}
        </Muted>
      )}
      {data && glb ? (
        <Muted>
          {data.pipeline} · {formatBytes(glb.bytes)}
          {data.validation
            ? ` · ${data.validation.passed ? t("assetViewPage.checksPassed") : t("assetViewPage.checksFailed")}`
            : ""}
        </Muted>
      ) : null}
    </div>
  )
}

/** A stored camera as the angles the viewer turns by. */
function spherical(camera: NonNullable<Note["camera"]>) {
  const [x, y, z] = camera.position.map((v, i) => v - camera.target[i]!) as [
    number,
    number,
    number,
  ]
  const length = Math.hypot(x, y, z) || 1
  return {
    azimuth: (Math.atan2(x, z) * 180) / Math.PI,
    elevation: (Math.asin(y / length) * 180) / Math.PI,
  }
}

function Asset({ id }: { id: string }) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const search = useSearchParams()
  const [run, setRun] = React.useState(search.get("run"))
  const [picked, setPicked] = React.useState(search.get("v"))
  // A link to another version of this asset (from an agent, say) has to switch to it.
  const wanted = search.get("v")
  const [asked, setAsked] = React.useState(wanted)
  if (wanted !== asked) {
    setAsked(wanted)
    setPicked(wanted)
  }
  const {
    data: asset,
    error,
    reload,
  } = useStudio<AssetDetail>(`/assets/${id}`, 4000)
  const version = picked ?? asset?.latest ?? ""
  const [against, setAgainst] = React.useState("")
  const [mode, setMode] = React.useState<Comparison["mode"]>("slider")
  const running = asset?.versions_detail.some((v) => v.status === "running")
  const { data: rec, reload: reloadVersion } = useStudio<VersionRecord>(
    version ? `/assets/${id}/versions/${version}` : null,
    running || run ? 2000 : 10000
  )
  const { data: otherRec } = useStudio<VersionRecord>(
    against && against !== version ? `/assets/${id}/versions/${against}` : null
  )
  const [opened, setOpened] = React.useState<Shown | null>(null)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  const [deleting, setDeleting] = React.useState(false)
  const [runFrom, setRunFrom] = React.useState<PlanRow | null>(null)
  const [budget, setBudget] = React.useState("")
  const [dest, setDest] = React.useState("")
  const [draft, setDraft] = React.useState<Draft | null>(null)
  const [view, setView] = React.useState("stages")
  const { data: notes, reload: reloadNotes } = useStudio<Note[]>(
    `/assets/${id}/notes`,
    4000
  )
  const [pinsShown, setPinsShown] = React.useState("open")
  const [controller, setController] = React.useState<Controller | null>(null)
  // The draft's spot is the one mark; notes are numbered pins.
  const marks = React.useMemo(
    () =>
      draft?.point ? [{ point: draft.point, size: 0.02, through: true }] : [],
    [draft]
  )
  // Pins belong to the version they were made on, and to the one made for them.
  const pins = React.useMemo<Pin[]>(
    () =>
      (notes ?? []).flatMap((n) => {
        const here = n.version === version || n.changed_in === version
        const open = ["open", "waiting", "changed"].includes(n.state)
        if (
          !n.point ||
          !here ||
          pinsShown === "none" ||
          (pinsShown === "open" && !open)
        )
          return []
        const tone =
          n.state === "done" || n.state === "declined" ? "done" : n.state
        const { point, node, local } = n
        return [{ id: n.id, label: n.id.slice(1), point, node, local, tone }]
      }),
    [notes, version, pinsShown]
  )
  const pin = React.useCallback(
    (point: [number, number, number], shot: string, hit: Hit, close: string) =>
      setDraft((d) => d && { ...d, point, shot, close, hit }),
    []
  )
  const select = React.useCallback(
    (hit: Hit) => {
      const { point, normal, object, material } = hit
      page.picked = { asset: id, version, point, normal, object, material }
      tellPage(true)
    },
    [id, version]
  )
  const openNote = React.useCallback(
    (noteId: string) => {
      page.note = noteId
      const note = notes?.find((n) => n.id === noteId)
      if (note?.camera)
        controller?.camera({
          ...spherical(note.camera),
          target: note.camera.target,
        })
      document
        .getElementById(`note-${noteId}`)
        ?.scrollIntoView({ block: "nearest", behavior: "smooth" })
      tellPage(true)
    },
    [notes, controller]
  )
  // What the agent's tools reach while this model is on screen.
  React.useEffect(() => {
    if (!controller) return
    page.viewer = {
      asset: id,
      version,
      controller,
      open: (other) => setPicked(other),
      compare: (other, how) => {
        if (other && !asset?.versions.includes(other))
          throw new Error(`No version ${other}`)
        setAgainst(other)
        if (how) setMode(how)
      },
    }
    tellPage()
    return () => {
      page.viewer = null
    }
  }, [controller, id, version, asset?.versions])

  const refresh = React.useCallback(() => {
    reload()
    reloadVersion()
  }, [reload, reloadVersion])

  if (error && !asset) return <Problem error={error} />
  if (!asset) return <Muted>{t("assetViewPage.loading")}</Muted>

  const file = (path: string): Shown => ({
    name: path,
    url: versionUrl(id, version, path),
  })
  const status = rec?.interrupted ? "interrupted" : (rec?.status ?? "planned")
  const pending = rec?.approvals.filter((a) => a.state === "pending") ?? []
  // A version waiting on a decision has nothing to resume yet.
  const resumable =
    rec &&
    ["failed", "cancelled", "interrupted", "awaiting-approval"].includes(
      status
    ) &&
    !pending.length &&
    !rec.error?.startsWith("plan:")
  const glb = mainGlb(rec)
  const otherGlb = mainGlb(otherRec)
  const compare: Comparison | undefined =
    glb && otherGlb && against !== version
      ? {
          src: versionUrl(id, against, otherGlb.path),
          labels: [version, against],
          mode,
        }
      : undefined
  const raw =
    rec &&
    Object.values(rec.artifacts).find(
      (a) => a.stage === "source" && a.kind === "mesh.glb"
    )
  const packaged = rec
    ? Object.values(rec.artifacts).filter((a) => a.stage === "package")
    : []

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

  /** Open this version's graph in the editor, as a workflow of the project. Opened again, it is
   * the one that was saved, with what was changed in it. */
  async function editWorkflow() {
    const workflowId = versionWorkflowId(id, version)
    try {
      const { workflows } = await studio<{ workflows: { id: string }[] }>(
        "/workflows"
      )
      if (!workflows.some((w) => w.id === workflowId)) {
        const { workflow } = await studio<{ workflow: Graph }>(
          `/assets/${id}/versions/${version}/workflow`
        )
        await studio(`/workflows/${workflowId}`, {
          method: "PUT",
          body: {
            workflow: {
              ...arrange(workflow),
              id: workflowId,
              label: `${asset!.name} ${version}`,
            },
            new: true,
          },
        })
      }
      router.push(`/workflows/edit/?id=${workflowId}&asset=${id}`)
    } catch (e) {
      failed(e)
    }
  }

  /** The workflow node a stage came from: exporting is one node and three stages. */
  function nodeOf(stage: string) {
    if (!["engine-import", "engine-check", "package"].includes(stage))
      return stage
    return (
      rec!.workflow?.nodes.find((n) => n.type === "engine.export")?.id ?? stage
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

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={asset.name}
        description={`${asset.category} · ${asset.engine} · ${asset.id}${asset.brief ? ` · ${asset.brief}` : ""}`}
      >
        {asset.publish_to ? (
          <PublishButton
            asset={id}
            version={rec?.exported ? version : null}
            published={asset.published}
            onPublished={reload}
          />
        ) : null}
        {resumable ? (
          <Button variant="outline" onClick={resume}>
            <RotateCcwIcon data-icon="inline-start" />{" "}
            {t("assetViewPage.resume", { version })}
          </Button>
        ) : null}
        <Button
          nativeButton={false}
          render={
            <Link
              href={`/assets/new/?asset=${id}${version ? `&from=${version}` : ""}`}
            />
          }
        >
          <GitBranchIcon data-icon="inline-start" />{" "}
          {t("assetViewPage.newVersion")}
        </Button>
        <Button variant="destructive" onClick={() => setDeleting(true)}>
          <Trash2Icon data-icon="inline-start" /> {t("assetViewPage.delete")}
        </Button>
      </PageTitle>

      {run ? <RunView key={run} id={run} compact onFinished={refresh} /> : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[220px_minmax(0,1fr)]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-sm">
              {t("assetViewPage.versions")}
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-1">
            {[...asset.versions_detail].reverse().map((v) => (
              <button
                key={v.version}
                type="button"
                aria-current={v.version === version}
                onClick={() => {
                  setPicked(v.version)
                  setDraft(null)
                }}
                className={cn(
                  "grid gap-1 rounded-md px-2 py-1.5 text-left hover:bg-muted",
                  v.version === version && "bg-muted"
                )}
              >
                <span className="text-sm font-medium">
                  {v.version}
                  {v.parent ? (
                    <span className="text-xs text-muted-foreground">
                      {" "}
                      {t("assetViewPage.from", { version: v.parent })}
                    </span>
                  ) : null}
                </span>
                <span className="flex flex-wrap gap-1">
                  <LevelBadge level={v.level} />
                  {v.interrupted || v.status !== "completed" ? (
                    <StatusBadge
                      status={v.interrupted ? "interrupted" : v.status}
                    />
                  ) : null}
                </span>
              </button>
            ))}
            {asset.versions_detail.length === 0 ? (
              <Muted>{t("assetViewPage.noVersions")}</Muted>
            ) : null}
          </CardContent>
        </Card>

        {rec ? (
          <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <LevelBadge level={rec.level} />
              <LicenceBadge classification={rec.licence?.classification} />
              <StatusBadge status={status} />
              {rec.exported && rec.level !== "exported" ? (
                <span className="text-xs text-amber-600 dark:text-amber-300">
                  {t("assetViewPage.notVerified")}
                </span>
              ) : null}
              <span className="text-xs text-muted-foreground">
                {rec.pipeline} ·{" "}
                {t("assetViewPage.started", {
                  time: rec.started_at ? when(rec.started_at) : "—",
                })}
                {rec.ended_at
                  ? ` · ${t("assetViewPage.ended", { time: when(rec.ended_at) })}`
                  : ""}
              </span>
            </div>
            <Problem error={rec.error ?? undefined} />

            <Tabs
              value={view}
              onValueChange={(v) => setView(String(v))}
              className="min-w-0 gap-4"
            >
              <TabsList>
                <TabsTrigger value="stages">
                  {t("assetViewPage.stages")}
                </TabsTrigger>
                <TabsTrigger value="workflow">
                  {t("assetViewPage.workflow")}
                </TabsTrigger>
              </TabsList>
              <TabsContent value="workflow" className="grid gap-2">
                {rec.plan.length > 0 && !running ? (
                  <Button
                    variant="outline"
                    size="sm"
                    className="justify-self-end"
                    onClick={editWorkflow}
                  >
                    <WorkflowIcon data-icon="inline-start" />{" "}
                    {t("assetViewPage.editWorkflow")}
                  </Button>
                ) : null}
                {rec.plan.length > 0 ? (
                  <PipelineCanvas
                    key={version}
                    plan={rec.plan}
                    stages={rec.stages}
                    approvals={rec.approvals}
                    artifacts={rec.artifacts}
                    actions={
                      rec.workflow && !running
                        ? {
                            onAgain: (stage) => runTo(stage, true),
                            onUntil: (stage) => runTo(stage, false),
                            onForget: forget,
                          }
                        : undefined
                    }
                    gates={{
                      src: (path) => versionUrl(id, version, path),
                      onOpen: (path) => setOpened(file(path)),
                      onDecide: (stage, approve) =>
                        setGate({ asset: id, version, stage, approve }),
                      onRead: () => setView("stages"),
                    }}
                  />
                ) : (
                  <Muted>{t("assetViewPage.waitingRun")}</Muted>
                )}
              </TabsContent>
              <TabsContent value="stages">
                <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
                  <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4">
                    <Card>
                      <CardHeader>
                        <CardTitle>
                          {glb || spritesOf(rec).length || soundsOf(rec).length
                            ? t("assetViewPage.result")
                            : t("assetViewPage.noResult")}
                        </CardTitle>
                        {glb ? (
                          <CardDescription className="font-mono text-xs">
                            {glb.path} · {formatBytes(glb.bytes)}
                          </CardDescription>
                        ) : null}
                        {glb && asset.versions.length > 1 ? (
                          <CardAction className="flex flex-wrap items-center justify-end gap-2">
                            {version !== asset.latest &&
                            status === "completed" ? (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={makeCurrent}
                                title={t("assetViewPage.makeNewestHint")}
                              >
                                {t("assetViewPage.makeNewest")}
                              </Button>
                            ) : null}
                            <span className="text-xs text-muted-foreground">
                              {t("assetViewPage.compareWith")}
                            </span>
                            <div className="w-28">
                              <Choice
                                value={against === version ? "" : against}
                                choices={[
                                  {
                                    value: "",
                                    label: t("assetViewPage.nothing"),
                                  },
                                  ...asset.versions
                                    .filter((v) => v !== version)
                                    .map((v) => ({ value: v, label: v })),
                                ]}
                                onChange={setAgainst}
                              />
                            </div>
                            {compare ? (
                              <div className="w-32">
                                <Choice
                                  value={mode}
                                  choices={[
                                    {
                                      value: "slider",
                                      label: t("assetViewPage.slider"),
                                    },
                                    {
                                      value: "side",
                                      label: t("assetViewPage.sideBySide"),
                                    },
                                  ]}
                                  onChange={(v) =>
                                    setMode(v as Comparison["mode"])
                                  }
                                />
                              </div>
                            ) : null}
                          </CardAction>
                        ) : null}
                      </CardHeader>
                      <CardContent className="grid gap-3">
                        {against &&
                        against !== version &&
                        otherRec &&
                        !otherGlb ? (
                          <Muted>
                            {t("assetViewPage.noModel", { version: against })}
                          </Muted>
                        ) : null}
                        {rec.stages.change?.status === "running" ? (
                          <LiveModel
                            key={version}
                            asset={id}
                            version={version}
                          />
                        ) : null}
                        {glb ? (
                          <GlbView
                            src={versionUrl(id, version, glb.path)}
                            className="h-[calc(100vh-24rem)] min-h-80"
                            tools
                            compare={compare}
                            marks={marks}
                            pins={pins}
                            onPin={openNote}
                            onSelect={select}
                            onController={setController}
                            onPick={draft ? pin : undefined}
                            actions={[
                              {
                                key: "n",
                                label: t("assetViewPage.addNote"),
                                run: () =>
                                  setDraft(
                                    (d) => d ?? { text: "", point: null }
                                  ),
                              },
                              ...(rec.parent &&
                              asset.versions.includes(rec.parent)
                                ? [
                                    {
                                      key: "c",
                                      label: t(
                                        "assetViewPage.compareWithVersion",
                                        {
                                          version: rec.parent,
                                        }
                                      ),
                                      run: () =>
                                        setAgainst((v) =>
                                          v ? "" : rec.parent!
                                        ),
                                    },
                                  ]
                                : []),
                              ...(["open", "all", "none"] as const).map(
                                (v) => ({
                                  label: t(`assetViewPage.notePins.${v}`),
                                  run: () => setPinsShown(v),
                                })
                              ),
                            ]}
                          />
                        ) : spritesOf(rec).length ? (
                          <SpriteResult asset={id} record={rec!} />
                        ) : soundsOf(rec).length ? (
                          <SoundResult key={version} asset={id} record={rec!} />
                        ) : (
                          <div className="checker h-[40vh] rounded-lg" />
                        )}
                        {canBrush(rec) &&
                        !canRecut(rec) &&
                        status !== "running" ? (
                          <PictureBrush
                            key={`brush-${version}`}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {canMakeParts(rec) && status !== "running" ? (
                          <AnimationParts
                            key={`parts-${version}`}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {canSkin(rec) &&
                        !canRecut(rec) &&
                        status !== "running" ? (
                          <NewSkin
                            key={`skin-${version}`}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {canRecut(rec) && status !== "running" ? (
                          <NeckCut
                            key={`neck-${version}`}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {canFix(rec) &&
                        !canRecut(rec) &&
                        status !== "running" ? (
                          <SpotFix
                            key={version}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {canMoveJoints(rec) && status !== "running" ? (
                          <MoveJoints
                            key={`joints-${version}`}
                            asset={id}
                            record={rec}
                            onStarted={setRun}
                          />
                        ) : null}
                        {glb ? (
                          <PhonePreview
                            key={`phone-${version}`}
                            asset={id}
                            version={version}
                          />
                        ) : null}
                        {raw && glb && raw.path !== glb.path ? (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setOpened(file(raw.path))}
                          >
                            {t("assetViewPage.showRaw")}
                          </Button>
                        ) : null}
                      </CardContent>
                    </Card>
                    <Tabs defaultValue="validation" className="min-w-0">
                      <TabsList className="max-w-full justify-start overflow-x-auto">
                        {glb ? (
                          <TabsTrigger value="checks">
                            {t("assetViewPage.checks")}
                          </TabsTrigger>
                        ) : null}
                        <TabsTrigger value="validation">
                          {t("assetViewPage.validation")}
                          {rec.validation && !rec.validation.passed ? " ✗" : ""}
                        </TabsTrigger>
                        <TabsTrigger value="licence">
                          {t("assetViewPage.licence")}
                        </TabsTrigger>
                        <TabsTrigger value="history">
                          {t("assetViewPage.history")}
                        </TabsTrigger>
                        <TabsTrigger value="provenance">
                          {t("assetViewPage.provenance")}
                        </TabsTrigger>
                        <TabsTrigger value="export">
                          {t("assetViewPage.export")}
                        </TabsTrigger>
                        {glb ? null : (
                          <TabsTrigger value="compare">
                            {t("assetViewPage.compare")}
                          </TabsTrigger>
                        )}
                      </TabsList>

                      {glb ? (
                        <TabsContent value="checks" className="pt-2">
                          <OutputsPanel
                            key={`${id}/${version}`}
                            asset={id}
                            version={version}
                            onStarted={setRun}
                          />
                        </TabsContent>
                      ) : null}

                      <TabsContent
                        value="validation"
                        className="grid gap-4 pt-2"
                      >
                        <Card>
                          <CardHeader>
                            <CardTitle>
                              {t("assetViewPage.assetChecks")}
                            </CardTitle>
                            <CardDescription>
                              {t("assetViewPage.assetChecksHint")}
                            </CardDescription>
                          </CardHeader>
                          <CardContent>
                            <Report
                              asset={id}
                              version={version}
                              path={rec.validation?.report}
                              absent={t("assetViewPage.notValidated")}
                              fix={
                                glb && status === "completed" ? rec : undefined
                              }
                              onNoted={reloadNotes}
                              onStarted={setRun}
                            />
                          </CardContent>
                        </Card>
                        <Card>
                          <CardHeader>
                            <CardTitle>
                              {t("assetViewPage.engineCheck")}
                            </CardTitle>
                            <CardDescription>
                              {t("assetViewPage.engineCheckHint")}
                            </CardDescription>
                          </CardHeader>
                          <CardContent>
                            <Report
                              asset={id}
                              version={version}
                              path={rec.engine_validation?.report}
                              absent={
                                rec.stages["engine-import"]?.reason ??
                                rec.stages["engine-import"]?.error ??
                                t("assetViewPage.notRun")
                              }
                              fix={
                                glb && status === "completed" ? rec : undefined
                              }
                              onNoted={reloadNotes}
                              onStarted={setRun}
                            />
                          </CardContent>
                        </Card>
                      </TabsContent>

                      <TabsContent value="licence" className="pt-2">
                        <Card>
                          <CardContent>
                            {rec.licence ? (
                              <LicencePanel licence={rec.licence} />
                            ) : (
                              <Muted>{t("assetViewPage.noLicence")}</Muted>
                            )}
                          </CardContent>
                        </Card>
                      </TabsContent>

                      <TabsContent value="history" className="pt-2">
                        <HistoryFeed
                          asset={id}
                          versions={asset.versions_detail}
                          notes={notes ?? []}
                          onOpen={(v) => {
                            setPicked(v)
                            setDraft(null)
                          }}
                        />
                      </TabsContent>

                      <TabsContent
                        value="provenance"
                        className="grid gap-4 pt-2"
                      >
                        <Card>
                          <CardHeader>
                            <CardTitle>
                              {t("assetViewPage.artifacts")}
                            </CardTitle>
                            <CardDescription>
                              {t("assetViewPage.artifactsHint")}
                            </CardDescription>
                          </CardHeader>
                          <CardContent>
                            <Table>
                              <TableHeader>
                                <TableRow>
                                  {[
                                    t("assetViewPage.artifact"),
                                    t("assetViewPage.kind"),
                                    t("assetViewPage.provider"),
                                    t("assetViewPage.modelSeed"),
                                    t("assetViewPage.fromColumn"),
                                    t("assetViewPage.licence"),
                                    "sha256",
                                  ].map((h) => (
                                    <TableHead key={h}>{h}</TableHead>
                                  ))}
                                </TableRow>
                              </TableHeader>
                              <TableBody>
                                {Object.entries(rec.artifacts).map(
                                  ([key, a]) => (
                                    <TableRow key={key}>
                                      <TableCell>
                                        <button
                                          type="button"
                                          className="font-mono text-xs underline underline-offset-4"
                                          onClick={() =>
                                            setOpened(file(a.path))
                                          }
                                        >
                                          {key}
                                        </button>
                                      </TableCell>
                                      <TableCell>{a.kind}</TableCell>
                                      <TableCell>
                                        {a.provider} {a.provider_version ?? ""}
                                      </TableCell>
                                      <TableCell>
                                        {[a.model, a.seed]
                                          .filter(
                                            (x) => x !== null && x !== undefined
                                          )
                                          .join(" · ")}
                                      </TableCell>
                                      <TableCell className="font-mono text-xs">
                                        {a.parents.join(", ")}
                                      </TableCell>
                                      <TableCell>
                                        <LicenceBadge
                                          classification={
                                            a.licence.classification
                                          }
                                        />
                                      </TableCell>
                                      <TableCell
                                        className="font-mono text-xs text-muted-foreground"
                                        title={a.sha256}
                                      >
                                        {a.sha256.slice(0, 12)}
                                      </TableCell>
                                    </TableRow>
                                  )
                                )}
                              </TableBody>
                            </Table>
                          </CardContent>
                        </Card>
                        <Card>
                          <CardHeader>
                            <CardTitle>{t("assetViewPage.settings")}</CardTitle>
                          </CardHeader>
                          <CardContent className="grid gap-2">
                            <pre className="overflow-x-auto rounded-lg bg-muted/40 p-3 text-xs">
                              {JSON.stringify(rec.params, null, 2)}
                            </pre>
                            <Button
                              variant="outline"
                              size="sm"
                              className="w-fit"
                              onClick={() => setOpened(file("version.json"))}
                            >
                              {t("assetViewPage.fullManifest")}
                            </Button>
                          </CardContent>
                        </Card>
                      </TabsContent>

                      <TabsContent value="export" className="pt-2">
                        <Card>
                          <CardHeader>
                            <CardTitle>{t("assetViewPage.package")}</CardTitle>
                            <CardDescription>
                              {rec.exported
                                ? t("assetViewPage.packaged", {
                                    engine: asset.engine,
                                  })
                                : t("assetViewPage.notPackaged")}
                            </CardDescription>
                          </CardHeader>
                          {rec.exported ? (
                            <CardContent className="grid gap-4">
                              <FileGrid
                                files={packaged.map((a) => ({
                                  ...file(a.path),
                                  bytes: a.bytes,
                                }))}
                              />
                              <div className="grid gap-1.5">
                                <Muted>
                                  {t("assetViewPage.destinationHint")}
                                </Muted>
                                <div className="flex flex-wrap gap-2">
                                  <Input
                                    value={dest}
                                    onChange={(e) => setDest(e.target.value)}
                                    placeholder="/path/to/game/assets/props"
                                    aria-label={t("assetViewPage.destination")}
                                    className="min-w-64 flex-1 font-mono text-xs"
                                  />
                                  <Button
                                    variant="outline"
                                    onClick={disclose}
                                    disabled={!dest}
                                  >
                                    {t("assetViewPage.writeDisclosure")}
                                  </Button>
                                </div>
                              </div>
                              <RobloxExport
                                key={version}
                                asset={id}
                                version={version}
                                to={dest}
                              />
                            </CardContent>
                          ) : null}
                        </Card>
                      </TabsContent>

                      <TabsContent value="compare" className="pt-2">
                        <Card>
                          <CardHeader>
                            <CardTitle>
                              {t("assetViewPage.compareVersions")}
                            </CardTitle>
                          </CardHeader>
                          <CardContent className="grid gap-4 md:grid-cols-2">
                            <CompareSide
                              asset={id}
                              versions={asset.versions}
                              initial={asset.versions.at(-2) ?? version}
                            />
                            <CompareSide
                              asset={id}
                              versions={asset.versions}
                              initial={asset.latest ?? version}
                            />
                          </CardContent>
                        </Card>
                      </TabsContent>
                    </Tabs>
                  </div>
                  <div className="grid content-start gap-4">
                    {pending.length ? (
                      <Card>
                        <CardHeader>
                          <CardTitle>
                            {t("assetViewPage.waitingDecision")}
                          </CardTitle>
                          <CardDescription>
                            {t("assetViewPage.decisionHint")}
                          </CardDescription>
                        </CardHeader>
                        <CardContent className="grid gap-2">
                          {pending.map((a) => (
                            <div key={a.stage_id} className="grid gap-2">
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-sm">
                                  {a.stage_id}{" "}
                                  <span className="text-muted-foreground">
                                    ({a.when})
                                  </span>
                                </span>
                                <DecideButtons
                                  onDecide={(approve) =>
                                    setGate({
                                      asset: id,
                                      version,
                                      stage: a.stage_id,
                                      approve,
                                    })
                                  }
                                />
                              </div>
                              {a.stage_id === "request" ? (
                                <RunRequest record={rec} />
                              ) : null}
                              {a.stage_id === "change" &&
                              rec.artifacts["script:script"] ? (
                                <ChangeScript
                                  asset={id}
                                  version={version}
                                  path={rec.artifacts["script:script"].path}
                                  textures={String(rec.params.textures ?? "")}
                                />
                              ) : null}
                              {/^build(-\d+)?$/.test(a.stage_id) ? (
                                // The script as it will run: read it before deciding.
                                <pre
                                  tabIndex={0}
                                  aria-label={a.stage_id}
                                  className="max-h-96 overflow-auto rounded-md border bg-muted p-2 font-mono text-xs"
                                >
                                  {String(
                                    rec.plan.find((r) => r.id === a.stage_id)
                                      ?.params?.script ?? ""
                                  )}
                                </pre>
                              ) : null}
                              {a.stage_id === "download" &&
                              rec.artifacts["listing:listing"] ? (
                                <MarketListing
                                  asset={id}
                                  version={version}
                                  path={rec.artifacts["listing:listing"].path}
                                />
                              ) : null}
                              {a.when === "before" ? (
                                <GatePictures record={rec} stage={a.stage_id} />
                              ) : null}
                              {rec.artifacts[`${a.stage_id}:image`] ? (
                                // eslint-disable-next-line @next/next/no-img-element -- the picture being decided on, as it is
                                <img
                                  src={versionUrl(
                                    id,
                                    version,
                                    rec.artifacts[`${a.stage_id}:image`]!.path
                                  )}
                                  alt={t("assetViewPage.stageDrew", {
                                    stage: a.stage_id,
                                  })}
                                  className="checker max-h-96 justify-self-center rounded-md"
                                />
                              ) : null}
                            </div>
                          ))}
                        </CardContent>
                      </Card>
                    ) : null}
                    {glb ? (
                      <ChangeNotes
                        asset={id}
                        version={version}
                        notes={notes ?? []}
                        draft={draft}
                        onDraft={setDraft}
                        onChanged={reloadNotes}
                        onCompare={(before, after) => {
                          setPicked(after)
                          setAgainst(before)
                          setDraft(null)
                        }}
                      />
                    ) : null}
                    {glb && status === "completed" ? (
                      <Variants
                        key={version}
                        asset={id}
                        version={version}
                        name={asset.name}
                        src={versionUrl(id, version, glb.path)}
                        onStarted={setRun}
                      />
                    ) : null}
                    <AssetDetails
                      key={asset.id}
                      asset={asset}
                      onSaved={reload}
                    />
                    <Card>
                      <CardHeader>
                        <CardTitle>{t("assetViewPage.stages")}</CardTitle>
                      </CardHeader>
                      <CardContent>
                        <StageTimeline
                          plan={rec.plan}
                          stages={rec.stages}
                          approvals={rec.approvals}
                          onRunFrom={running ? undefined : setRunFrom}
                          onOpenLog={(s) =>
                            rec.stages[s]?.log &&
                            setOpened(file(rec.stages[s].log!))
                          }
                        />
                        {rec.plan.length === 0 ? (
                          <Muted>{t("assetViewPage.waitingRun")}</Muted>
                        ) : null}
                      </CardContent>
                    </Card>
                  </div>
                </div>
              </TabsContent>
            </Tabs>
          </div>
        ) : null}
      </div>

      <FileDialog file={opened} onClose={() => setOpened(null)} />
      <Confirm
        open={!!runFrom}
        title={t("assetViewPage.runFromTitle", { stage: runFrom?.title })}
        description={t("assetViewPage.runFromDescription")}
        action={t("panels.runFromHere")}
        onConfirm={() => rerun(runFrom!.id)}
        onClose={() => {
          setRunFrom(null)
          setBudget("")
        }}
      >
        {/* Only while no kept stage was built to the old budget. A workflow's is in its file. */}
        {runFrom &&
        rec &&
        !rec.pipeline.startsWith("workflow-") &&
        rec.plan.findIndex((r) => r.params?.max_triangles !== undefined) >=
          rec.plan.findIndex((r) => r.id === runFrom.id) ? (
          <div className="grid gap-1.5">
            <Label htmlFor="rerun-budget">
              {t("assetViewPage.rerunBudget")}
            </Label>
            <Input
              id="rerun-budget"
              type="number"
              min={1}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>
        ) : null}
      </Confirm>
      <DecideDialog
        gate={gate}
        onClose={() => setGate(null)}
        onDecided={(next) => {
          if (next) setRun(next.id)
          refresh()
        }}
      />
      <Confirm
        open={deleting}
        title={t("assetViewPage.deleteTitle", { name: asset.name })}
        description={t("assetViewPage.deleteDescription", { id: asset.id })}
        action={t("assetViewPage.delete")}
        destructive
        onClose={() => setDeleting(false)}
        onConfirm={async () => {
          await studio(`/assets/${id}`, { method: "DELETE" })
          done(t("assetViewPage.deleted"))
          router.push("/assets/")
        }}
      />
    </div>
  )
}

function FromQuery() {
  const { t } = useTranslation("studio")
  const id = useSearchParams().get("id")
  return id ? (
    <Asset key={id} id={id} />
  ) : (
    <Link href="/assets/" className="underline">
      {t("assetViewPage.pickAsset")}
    </Link>
  )
}

export default function AssetPage() {
  return (
    <React.Suspense>
      <FromQuery />
    </React.Suspense>
  )
}

/** The pictures a gated stage is about to be made from. */
function GatePictures({
  record,
  stage,
}: {
  record: VersionRecord
  stage: string
}) {
  const { t } = useTranslation("studio")
  const inputs = record.plan.find((row) => row.id === stage)?.inputs ?? {}
  return (
    <div className="grid grid-cols-2 gap-2">
      {Object.entries(inputs).map(([name, ref]) => {
        const art = record.artifacts[ref]
        return art?.kind.startsWith("image.") ? (
          <figure key={name} className="grid gap-1 text-center">
            {/* eslint-disable-next-line @next/next/no-img-element -- the picture being decided on, as it is */}
            <img
              src={versionUrl(record.asset_id, record.version, art.path)}
              alt={t("assetViewPage.picture", {
                name: name === "image" ? t("assetViewPage.front") : name,
              })}
              className="checker max-h-64 justify-self-center rounded-md"
            />
            <figcaption className="text-xs text-muted-foreground">
              {name === "image" ? t("assetViewPage.front") : name}
            </figcaption>
          </figure>
        ) : null
      })}
    </div>
  )
}
