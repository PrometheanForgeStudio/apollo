"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { PencilIcon, PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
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
import { FileField } from "@/components/studio/param-form"
import { StageTimeline } from "@/components/studio/panels"
import { studio, useStudio } from "@/lib/studio/api"
import { CATEGORIES, ENGINES } from "@/lib/studio/asset-kinds"
import type { AssetDetail, PlanRow, Run } from "@/lib/studio/types"
import {
  arrange,
  inputOf,
  setDefault,
  type Graph,
  type NodeKinds,
} from "@/lib/studio/workflow"

// What the create-asset skill can make, so what the assistant is offered for.
const MODEL_CATEGORIES = ["prop", "environment", "character"]

type Template = {
  id: string
  category: string
  title: string
  description: string
  /** Changes a version the asset already has, so a new asset has no use for it. */
  needs_version: boolean
}
type Saved = { id: string; label: string; nodes: number }
type Choosing = { template: Template } | { saved: Saved } | "assistant"
type Plan = { ok: boolean; plan?: PlanRow[]; error?: string }

/** The first setting that takes this input, which says what kind of thing it is. */
function takenBy(graph: Graph, input: string) {
  for (const node of graph.nodes)
    for (const [param, value] of Object.entries(node.params ?? {}))
      if (inputOf(value) === input) return { node, param }
}

/** The graph with what was typed as what its inputs give, so the editor runs it again as it is. */
function filled(
  graph: Graph,
  kinds: NodeKinds,
  values: Record<string, string>
): Graph {
  let next = graph
  for (const [input, text] of Object.entries(values)) {
    const taken = takenBy(graph, input)
    if (!taken || !text) continue
    const kind = kinds[taken.node.type]?.params[taken.param]?.kind
    const value =
      kind === "number"
        ? Number(text)
        : kind === "bool"
          ? text === "true"
          : text
    // A licence declared for the file that was there says nothing about another one.
    if (taken.param === "path" && value !== graph.inputs?.[input]?.default)
      for (const [name, unsaid] of [
        ["licence", "unknown"],
        ["licence_note", ""],
      ] as const) {
        const written = taken.node.params?.[name]
        const source = inputOf(written)
        if (source !== null) next = setDefault(next, source, unsaid)
        else if (written !== undefined)
          next = {
            ...next,
            nodes: next.nodes.map((n) =>
              n.id === taken.node.id
                ? { ...n, params: { ...n.params, [name]: unsaid } }
                : n
            ),
          }
      }
    next = setDefault(next, input, value)
  }
  return next
}

function NewAsset() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const search = useSearchParams()
  const reviseId = search.get("asset")
  const fromVersion = search.get("from")
  const { data: library, error } = useStudio<{ templates: Template[] }>(
    "/workflow-templates"
  )
  const { data: workflows } = useStudio<{ workflows: Saved[] }>("/workflows")
  const { data: types } = useStudio<{ types: NodeKinds }>("/workflow-types")
  const { data: asset } = useStudio<AssetDetail>(
    reviseId ? `/assets/${reviseId}` : null
  )

  const [choice, setChoice] = React.useState<Choosing | null>(null)
  const [name, setName] = React.useState("")
  const [category, setCategory] = React.useState("prop")
  const [engine, setEngine] = React.useState("godot")
  const [brief, setBrief] = React.useState("")
  const [meant, setMeant] = React.useState<Meant>({})
  const [picture, setPicture] = React.useState<File | null>(null)
  const [asDefault, setAsDefault] = React.useState(false)
  const [given, setGiven] = React.useState<Record<string, string>>({})
  const [remote, setRemote] = React.useState(false)
  const [planned, setPlanned] = React.useState<{
    key: string
    plan: Plan
  } | null>(null)
  const [busy, setBusy] = React.useState(false)
  // An asset whose creation worked but whose run didn't: don't create it twice.
  const [created, setCreated] = React.useState<string | null>(null)

  const assistant = choice === "assistant"
  const picked =
    choice && choice !== "assistant"
      ? "template" in choice
        ? choice.template.id
        : choice.saved.id
      : null
  const about = new URLSearchParams({
    category: (reviseId ? asset?.category : category) ?? "",
    kind: (reviseId ? asset?.kind : meant.kind) ?? "",
    target: (reviseId ? asset?.target : meant.target) ?? "",
    tier: (reviseId ? asset?.tier : meant.tier) ?? "",
  })
  const { data: fetched, error: graphError } = useStudio<{ workflow: Graph }>(
    choice && choice !== "assistant"
      ? "template" in choice
        ? `/workflow-templates/${choice.template.id}?${about}`
        : `/workflows/${choice.saved.id}`
      : null
  )
  const graph = fetched?.workflow.id === picked ? fetched?.workflow : undefined
  const inputs = Object.entries(graph?.inputs ?? {})

  /** What a run gets for an input: what was typed, or what the page already knows. */
  function valueOf(input: string) {
    if (input in given) return given[input]!
    const param = graph && takenBy(graph, input)?.param
    if (param === "version") return fromVersion ?? ""
    if (param === "prompt") return brief || asset?.brief || ""
    return ""
  }
  const values = Object.fromEntries(
    inputs.map(([input]) => [input, valueOf(input)]).filter(([, v]) => v)
  )
  const missing = inputs.some(
    ([input, spec]) => spec.default === undefined && !values[input]
  )

  const key = graph
    ? JSON.stringify({
        workflow: graph,
        allow_remote: remote,
        engine: asset?.engine ?? engine,
      })
    : ""

  React.useEffect(() => {
    if (!key) return
    let cancelled = false
    const timer = setTimeout(async () => {
      const plan = await studio<Plan>("/workflow-plan", {
        method: "POST",
        body: JSON.parse(key) as object,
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

  function choose(next: Choosing | null) {
    setChoice(next)
    setGiven({})
    if (next === "assistant") {
      if (!MODEL_CATEGORIES.includes(category)) setCategory("prop")
    } else if (next && "template" in next) {
      const made = next.template.category
      if (CATEGORIES.includes(made)) setCategory(made)
    }
  }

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

  const named = !!reviseId || !!name.trim()
  const usable = !!graph && !!types && named
  const templates = (library?.templates ?? []).filter(
    (x) => reviseId || !x.needs_version
  )

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={
          reviseId
            ? t("newAssetPage.newVersionOf", { name: asset?.name ?? reviseId })
            : t("newAssetPage.title")
        }
        description={`${
          choice
            ? t("newAssetPage.describeRun")
            : t("newAssetPage.describeStart")
        }${reviseId ? ` ${t("newAssetPage.earlierStay")}` : ""}`}
      >
        {choice ? (
          <Button variant="outline" onClick={() => choose(null)}>
            {t("newAssetPage.another")}
          </Button>
        ) : null}
      </PageTitle>
      <Problem error={error} />
      <Problem error={graphError} />

      {!choice ? (
        <>
          {reviseId ? (
            <Start
              title={t("newAssetPage.assetWorkflow")}
              description={t("newAssetPage.assetWorkflowHint")}
              action={t("workflows.useAction")}
              label={t("workflows.use", {
                name: t("newAssetPage.assetWorkflow"),
              })}
              onUse={() => router.push(`/workflows/edit/?asset=${reviseId}`)}
            />
          ) : (
            <Start
              title={t("newAssetPage.way.assistant")}
              description={t("newAssetPage.assistantHint")}
              action={t("workflows.useAction")}
              label={t("workflows.use", {
                name: t("newAssetPage.way.assistant"),
              })}
              onUse={() => choose("assistant")}
            />
          )}
          {workflows?.workflows.length ? (
            <>
              <h2 className="font-medium">{t("workflows.yours")}</h2>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {workflows.workflows.map((w) => (
                  <Start
                    key={w.id}
                    title={w.label}
                    description={`${w.id} · ${t("workflows.nodes", { count: w.nodes })}`}
                    action={t("workflows.useAction")}
                    label={t("workflows.use", { name: w.label })}
                    onUse={() => choose({ saved: w })}
                  />
                ))}
              </div>
            </>
          ) : null}
          <h2 className="font-medium">{t("workflows.library")}</h2>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {templates.map((template) => (
              <Start
                key={template.id}
                title={template.title}
                description={template.description}
                badge={template.category}
                action={t("workflows.useAction")}
                label={t("workflows.use", { name: template.title })}
                onUse={() => choose({ template })}
              />
            ))}
          </div>
        </>
      ) : (
        <div
          className={
            assistant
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
                    <Label htmlFor="category">
                      {t("newAssetPage.category")}
                    </Label>
                    <Choice
                      id="category"
                      value={category}
                      choices={(assistant ? MODEL_CATEGORIES : CATEGORIES).map(
                        (c) => ({ value: c, label: c })
                      )}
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
                  {assistant ? (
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
            {!assistant && graph && inputs.length ? (
              <Card>
                <CardHeader>
                  <CardTitle>{t("newAssetPage.inputs")}</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-4">
                  {inputs.map(([input, spec]) => {
                    const id = `input-${input}`
                    const param = takenBy(graph, input)
                    const kind =
                      param &&
                      types?.types[param.node.type]?.params[param.param]
                    const value = valueOf(input)
                    const set = (v: string) =>
                      setGiven({ ...given, [input]: v })
                    return (
                      <div key={input} className="grid gap-1.5">
                        <Label htmlFor={id}>
                          {spec.title ?? input}
                          {spec.default === undefined ? " *" : ""}
                        </Label>
                        {param?.param === "path" ? (
                          <FileField id={id} value={value} onChange={set} />
                        ) : param?.param === "version" ? (
                          <Choice
                            id={id}
                            value={value}
                            choices={(asset?.versions_detail ?? []).map(
                              (v) => ({ value: v.version, label: v.version })
                            )}
                            onChange={set}
                          />
                        ) : kind?.lines ? (
                          <Textarea
                            id={id}
                            className="max-h-64"
                            value={value}
                            placeholder={String(spec.default ?? "")}
                            onChange={(e) => set(e.target.value)}
                          />
                        ) : (
                          <Input
                            id={id}
                            value={value}
                            placeholder={String(spec.default ?? "")}
                            onChange={(e) => set(e.target.value)}
                          />
                        )}
                      </div>
                    )
                  })}
                </CardContent>
              </Card>
            ) : null}
          </div>
          {assistant ? null : (
            <Card className="h-fit">
              <CardHeader>
                <CardTitle>{t("newAssetPage.plan")}</CardTitle>
                <CardDescription>{t("newAssetPage.planHint")}</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {!plan ? <Muted>{t("newAssetPage.planning")}</Muted> : null}
                <Problem error={plan?.ok === false ? plan.error : undefined} />
                {plan?.plan ? <StageTimeline plan={plan.plan} /> : null}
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
                <Button
                  onClick={() => start(true)}
                  disabled={busy || !usable || missing || plan?.ok === false}
                >
                  {busy ? (
                    <Spinner data-icon="inline-start" />
                  ) : (
                    <PlayIcon data-icon="inline-start" />
                  )}
                  {reviseId
                    ? t("newAssetPage.runNewVersion")
                    : t("newAssetPage.createAndRun")}
                </Button>
                <Button
                  variant="outline"
                  onClick={() => start(false)}
                  disabled={busy || !usable}
                >
                  <PencilIcon data-icon="inline-start" />
                  {t("newAssetPage.openFirst")}
                </Button>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}

function Start({
  title,
  description,
  badge,
  action,
  label,
  onUse,
}: {
  title: string
  description: string
  badge?: string
  action: string
  label: string
  onUse: () => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardFooter className="mt-auto justify-between gap-2">
        {badge ? <Badge variant="secondary">{badge}</Badge> : <span />}
        <Button variant="outline" size="sm" aria-label={label} onClick={onUse}>
          {action}
        </Button>
      </CardFooter>
    </Card>
  )
}

export default function NewAssetPage() {
  return (
    <React.Suspense>
      <NewAsset />
    </React.Suspense>
  )
}
