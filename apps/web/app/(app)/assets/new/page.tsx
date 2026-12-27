"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { PlayIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"
import { Textarea } from "@workspace/ui/components/textarea"

import {
  Choice,
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@/components/studio/common"
import { MeantFields, type Meant } from "@/components/studio/meant"
import {
  ParamForm,
  defaults,
  visible,
  type ParamValues,
} from "@/components/studio/param-form"
import { StageTimeline } from "@/components/studio/panels"
import { assetHref, studio, useStudio } from "@/lib/studio/api"
import type {
  AssetDetail,
  PipelineInfo,
  PlanRow,
  Run,
  VersionRecord,
} from "@/lib/studio/types"

const CATEGORIES = [
  "prop",
  "environment",
  "character",
  "sprite",
  "texture",
  "ui",
  "audio",
  "music",
  "vfx",
  "other",
]
// What the create-asset skill can make, so what the assistant is offered for.
const MODEL_CATEGORIES = ["prop", "environment", "character"]
const WAYS = [
  { value: "assistant", label: "The assistant models it in Blender" },
  { value: "pipeline", label: "A pipeline, run once" },
]
const ENGINES = [
  { value: "godot", label: "Godot 4" },
  { value: "unreal", label: "Unreal (import check + package)" },
  { value: "unity", label: "Unity 6 (import check + package)" },
  { value: "generic", label: "Generic GLB" },
]

type Past = { runs: number; typical: number; shortest: number; longest: number }
type Plan = {
  ok: boolean
  plan?: PlanRow[]
  error?: string
  past_minutes?: Past | null
}

function NewAsset() {
  const router = useRouter()
  const search = useSearchParams()
  const reviseId = search.get("asset")
  const fromVersion = search.get("from")
  const { data: pipelines, error } = useStudio<PipelineInfo[]>("/pipelines")
  const { data: asset } = useStudio<AssetDetail>(
    reviseId ? `/assets/${reviseId}` : null
  )
  const { data: source } = useStudio<VersionRecord>(
    reviseId && fromVersion
      ? `/assets/${reviseId}/versions/${fromVersion}`
      : null
  )

  const [name, setName] = React.useState("")
  const [category, setCategory] = React.useState("prop")
  const [engine, setEngine] = React.useState("godot")
  const [brief, setBrief] = React.useState("")
  const [meant, setMeant] = React.useState<Meant>({})
  const [picture, setPicture] = React.useState<File | null>(null)
  const [asDefault, setAsDefault] = React.useState(false)
  const [picked, setPicked] = React.useState<string | null>(null)
  const [edits, setEdits] = React.useState<ParamValues>({})
  const [remote, setRemote] = React.useState(false)
  const [planned, setPlanned] = React.useState<{
    key: string
    plan: Plan
  } | null>(null)
  const [busy, setBusy] = React.useState(false)
  // An asset whose creation worked but whose run didn't: don't create it twice.
  const [created, setCreated] = React.useState<string | null>(null)

  const [way, setWay] = React.useState("assistant")

  // A new version starts from an earlier run's settings, so it stays with pipelines.
  const isModel = !reviseId && MODEL_CATEGORIES.includes(category)
  const byAssistant = isModel && way === "assistant"

  const pipelineId = picked ?? source?.pipeline ?? "prop-3d"
  const pipeline = pipelines?.find((p) => p.id === pipelineId)
  const values = React.useMemo<ParamValues>(() => {
    if (!pipeline) return {}
    const base = defaults(pipeline.params)
    if ("brief" in base && brief) base.brief = brief
    if (source)
      for (const [k, v] of Object.entries(source.params))
        if (k in base && v !== null && v !== undefined) base[k] = String(v)
    return { ...base, ...edits }
  }, [pipeline, source, edits, brief])

  // The body of a plan or run request: only the fields that show, plus what the asset itself says.
  const request = React.useMemo(() => {
    if (!pipeline) return null
    const params: Record<string, string> = Object.fromEntries(
      pipeline.params
        .filter((p) => visible(p, values))
        .map((p) => [p.name, values[p.name] ?? ""])
    )
    // The asset's brief drives the concept stage; the pipeline doesn't declare it as a field.
    if (
      ["prop-3d-from-brief", "sprite-2d", "music", "sfx"].includes(pipeline.id)
    )
      params.brief = brief || asset?.brief || ""
    return { pipeline: pipeline.id, params }
  }, [pipeline, values, brief, asset])
  const key =
    request && !byAssistant
      ? JSON.stringify({ ...request, engine: asset?.engine ?? engine })
      : ""

  React.useEffect(() => {
    if (!key) return
    const { pipeline, params, engine } = JSON.parse(key) as {
      pipeline: string
      params: Record<string, string>
      engine: string
    }
    let cancelled = false
    const timer = setTimeout(async () => {
      const plan = await studio<Plan>("/plan", {
        method: "POST",
        body: { pipeline, params: { ...params, engine } },
      }).catch((e: Error): Plan => ({ ok: false, error: e.message }))
      if (!cancelled) setPlanned({ key, plan })
    }, 400)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [key])

  const plan = planned?.key === key ? planned.plan : null
  const usesRemote = plan?.plan?.some((r) => r.remote) ?? false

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

  async function ask() {
    setBusy(true)
    try {
      const id = await makeAsset()
      const about = [
        brief,
        picture
          ? "It has a reference picture: look at it with view_reference."
          : "",
      ]
        .filter(Boolean)
        .join(" ")
      router.push(
        `/assistant/?ask=${encodeURIComponent(`Make the model for the asset ${id} (${name}). Read the create-asset skill first. ${about}`.trim())}`
      )
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  async function start() {
    if (!request) return
    setBusy(true)
    try {
      const id = reviseId ?? (await makeAsset())
      const run = await studio<Run>(`/assets/${id}/run`, {
        method: "POST",
        body: { ...request, from_version: fromVersion, allow_remote: remote },
      })
      done(
        run.status === "queued" ? "Queued behind other heavy work" : "Started"
      )
      router.push(assetHref(id, { run: run.id }))
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  const ready = !!request && plan?.ok !== false && (!!reviseId || !!name.trim())

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={
          reviseId ? `New version of ${asset?.name ?? reviseId}` : "New asset"
        }
        description={
          reviseId
            ? `${fromVersion ? `Starts from ${fromVersion}'s settings. ` : ""}Earlier versions stay as they are.`
            : byAssistant
              ? "Describe it and the assistant builds it."
              : "Describe it, pick a pipeline, check the plan, run."
        }
      />
      <Problem error={error} />
      <div
        className={
          byAssistant
            ? "grid max-w-3xl gap-4"
            : "grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,460px)]"
        }
      >
        <div className="grid content-start gap-4">
          {!reviseId ? (
            <Card>
              <CardHeader>
                <CardTitle>The asset</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="name">Name</Label>
                  <Input
                    id="name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Oak crate"
                    autoFocus
                  />
                </div>
                <div className="grid gap-1.5">
                  <Label htmlFor="category">Category</Label>
                  <Choice
                    id="category"
                    value={category}
                    choices={CATEGORIES.map((c) => ({ value: c, label: c }))}
                    onChange={setCategory}
                  />
                </div>
                <div className="grid gap-1.5">
                  <Label htmlFor="engine">Engine</Label>
                  <Choice
                    id="engine"
                    value={engine}
                    choices={ENGINES}
                    onChange={setEngine}
                  />
                </div>
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="brief">Brief</Label>
                  <Textarea
                    id="brief"
                    value={brief}
                    onChange={(e) => setBrief(e.target.value)}
                    rows={2}
                    placeholder="What it is and where it is used (kept with the asset)"
                  />
                </div>
                <MeantFields value={meant} onChange={setMeant} />
                <label className="flex items-center gap-2 text-sm sm:col-span-2">
                  <Checkbox
                    checked={asDefault}
                    onCheckedChange={(on) => setAsDefault(on === true)}
                  />
                  Keep target, detail and style as the project’s default
                </label>
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="picture">Reference picture</Label>
                  <Input
                    id="picture"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(e) => setPicture(e.target.files?.[0] ?? null)}
                  />
                </div>
                {isModel ? (
                  <div className="grid gap-1.5 sm:col-span-2">
                    <Label htmlFor="way">How to make it</Label>
                    <Choice
                      id="way"
                      value={way}
                      choices={WAYS}
                      onChange={setWay}
                    />
                    <Muted>
                      {byAssistant
                        ? "It builds the model in Blender, looks at renders and fixes what is wrong."
                        : "Makes the mesh once from the source you pick, then cleans and checks it."}
                    </Muted>
                  </div>
                ) : null}
                {byAssistant ? (
                  <Button
                    type="button"
                    className="justify-self-start sm:col-span-2"
                    disabled={busy || !name.trim()}
                    onClick={ask}
                  >
                    {busy ? <Spinner data-icon="inline-start" /> : null}
                    Make it with the assistant
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ) : null}
          {byAssistant ? null : (
            <Card>
              <CardHeader>
                <CardTitle>Pipeline</CardTitle>
                <CardDescription>{pipeline?.description}</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4">
                {pipelines ? (
                  <Choice
                    value={pipelineId}
                    choices={pipelines.map((p) => ({
                      value: p.id,
                      label: p.title,
                    }))}
                    onChange={(id) => {
                      setPicked(id)
                      setEdits({})
                    }}
                  />
                ) : null}
                {pipeline ? (
                  <ParamForm
                    params={pipeline.params}
                    values={values}
                    onChange={setEdits}
                  />
                ) : null}
              </CardContent>
            </Card>
          )}
        </div>
        {byAssistant ? null : (
          <Card className="h-fit">
            <CardHeader>
              <CardTitle>Plan</CardTitle>
              <CardDescription>
                What will run, with which tool, and whether this machine can run
                it. Nothing runs until you start.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3">
              {!plan ? <Muted>Working out the plan…</Muted> : null}
              <Problem error={plan?.ok === false ? plan.error : undefined} />
              {plan?.plan ? <StageTimeline plan={plan.plan} /> : null}
              {plan?.past_minutes ? (
                <Muted>
                  Here this took about {plan.past_minutes.typical} min (
                  {plan.past_minutes.shortest} to {plan.past_minutes.longest},
                  over {plan.past_minutes.runs} runs).
                </Muted>
              ) : null}
              <div className="flex items-start gap-2">
                <Switch
                  id="remote"
                  checked={remote}
                  onCheckedChange={setRemote}
                />
                <Label htmlFor="remote" className="leading-snug">
                  Allow remote services for this run (your inputs leave this
                  machine, and it may cost money)
                </Label>
              </div>
              {usesRemote ? (
                <p className="text-xs text-amber-600 dark:text-amber-300">
                  This plan uses a remote service.
                </p>
              ) : null}
              <Button onClick={start} disabled={busy || !ready}>
                {busy ? (
                  <Spinner data-icon="inline-start" />
                ) : (
                  <PlayIcon data-icon="inline-start" />
                )}
                {reviseId ? "Run the new version" : "Create and run"}
              </Button>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}

export default function NewAssetPage() {
  return (
    <React.Suspense>
      <NewAsset />
    </React.Suspense>
  )
}
