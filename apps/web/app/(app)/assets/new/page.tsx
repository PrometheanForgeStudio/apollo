"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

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
const WAYS = ["assistant", "pipeline"] as const
const ENGINES = ["godot", "unreal", "unity", "generic"] as const

type Past = { runs: number; typical: number; shortest: number; longest: number }
type Plan = {
  ok: boolean
  plan?: PlanRow[]
  error?: string
  past_minutes?: Past | null
}

function NewAsset() {
  const { t } = useTranslation("studio")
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

  // A workflow is run from its file, so it is not one of the pipelines to pick from.
  const sourcePipeline = source?.pipeline.startsWith("workflow-")
    ? undefined
    : source?.pipeline
  const pipelineId = picked ?? sourcePipeline ?? "prop-3d"
  const pipeline = pipelines?.find((p) => p.id === pipelineId)
  const values = React.useMemo<ParamValues>(() => {
    if (!pipeline) return {}
    const base = defaults(pipeline.params)
    if ("brief" in base && brief) base.brief = brief
    if (source)
      for (const [k, v] of Object.entries(source.params)) {
        // A budget that came from the detail tier is asked of the tier again.
        if (k === "max_triangles" && source.params.budget_from_tier) continue
        if (k in base && v !== null && v !== undefined) base[k] = String(v)
      }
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
    const drawsFromBrief = [
      "prop-3d-from-brief",
      "sprite-2d",
      "texture-pbr",
      "music",
      "sfx",
    ]
    if (drawsFromBrief.includes(pipeline.id))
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
        run.status === "queued"
          ? t("newAssetPage.queued")
          : t("newAssetPage.started")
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
          reviseId
            ? t("newAssetPage.newVersionOf", { name: asset?.name ?? reviseId })
            : t("newAssetPage.title")
        }
        description={
          reviseId
            ? `${fromVersion ? `${t("newAssetPage.startsFrom", { version: fromVersion })} ` : ""}${t("newAssetPage.earlierStay")}`
            : byAssistant
              ? t("newAssetPage.describeAssistant")
              : t("newAssetPage.describePipeline")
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
                <CardTitle>{t("newAssetPage.theAsset")}</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="name">{t("newAssetPage.name")}</Label>
                  <Input
                    id="name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder={t("newAssetPage.namePlaceholder")}
                    autoFocus
                  />
                </div>
                <div className="grid gap-1.5">
                  <Label htmlFor="category">{t("newAssetPage.category")}</Label>
                  <Choice
                    id="category"
                    value={category}
                    choices={CATEGORIES.map((c) => ({ value: c, label: c }))}
                    onChange={setCategory}
                  />
                </div>
                <div className="grid gap-1.5">
                  <Label htmlFor="engine">{t("newAssetPage.engine")}</Label>
                  <Choice
                    id="engine"
                    value={engine}
                    choices={ENGINES.map((e) => ({
                      value: e,
                      label: t(`newAssetPage.engines.${e}`),
                    }))}
                    onChange={setEngine}
                  />
                </div>
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="brief">{t("newAssetPage.brief")}</Label>
                  <Textarea
                    id="brief"
                    value={brief}
                    onChange={(e) => setBrief(e.target.value)}
                    rows={2}
                    placeholder={t("newAssetPage.briefPlaceholder")}
                  />
                </div>
                <MeantFields value={meant} onChange={setMeant} />
                <label className="flex items-center gap-2 text-sm sm:col-span-2">
                  <Checkbox
                    checked={asDefault}
                    onCheckedChange={(on) => setAsDefault(on === true)}
                  />
                  {t("newAssetPage.keepDefault")}
                </label>
                <div className="grid gap-1.5 sm:col-span-2">
                  <Label htmlFor="picture">{t("newAssetPage.picture")}</Label>
                  <Input
                    id="picture"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(e) => setPicture(e.target.files?.[0] ?? null)}
                  />
                </div>
                {isModel ? (
                  <div className="grid gap-1.5 sm:col-span-2">
                    <Label htmlFor="way">{t("newAssetPage.howToMake")}</Label>
                    <Choice
                      id="way"
                      value={way}
                      choices={WAYS.map((w) => ({
                        value: w,
                        label: t(`newAssetPage.way.${w}`),
                      }))}
                      onChange={setWay}
                    />
                    <Muted>
                      {byAssistant
                        ? t("newAssetPage.assistantHint")
                        : t("newAssetPage.pipelineHint")}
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
                    {t("newAssetPage.makeWithAssistant")}
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ) : null}
          {byAssistant ? null : (
            <Card>
              <CardHeader>
                <CardTitle>{t("newAssetPage.pipeline")}</CardTitle>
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
              <CardTitle>{t("newAssetPage.plan")}</CardTitle>
              <CardDescription>{t("newAssetPage.planHint")}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3">
              {!plan ? <Muted>{t("newAssetPage.planning")}</Muted> : null}
              <Problem error={plan?.ok === false ? plan.error : undefined} />
              {plan?.plan ? <StageTimeline plan={plan.plan} /> : null}
              {plan?.past_minutes ? (
                <Muted>
                  {t("newAssetPage.tookAbout", {
                    count: plan.past_minutes.runs,
                    typical: plan.past_minutes.typical,
                    shortest: plan.past_minutes.shortest,
                    longest: plan.past_minutes.longest,
                  })}
                </Muted>
              ) : null}
              <div className="flex items-start gap-2">
                <Switch
                  id="remote"
                  checked={remote}
                  onCheckedChange={setRemote}
                />
                <Label htmlFor="remote" className="leading-snug">
                  {t("newAssetPage.allowRemote")}
                </Label>
              </div>
              {usesRemote ? (
                <p className="text-xs text-amber-600 dark:text-amber-300">
                  {t("newAssetPage.usesRemote")}
                </p>
              ) : null}
              <Button onClick={start} disabled={busy || !ready}>
                {busy ? (
                  <Spinner data-icon="inline-start" />
                ) : (
                  <PlayIcon data-icon="inline-start" />
                )}
                {reviseId
                  ? t("newAssetPage.runNewVersion")
                  : t("newAssetPage.createAndRun")}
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
