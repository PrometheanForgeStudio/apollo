"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { PageTitle, Problem } from "@workspace/studio-web/ui"
import { type Meant } from "@/components/studio/meant"
import { useStudio } from "@workspace/studio-web/api"
import { CATEGORIES } from "@/lib/studio/asset-kinds"
import type { AssetDetail } from "@/lib/studio/types"
import { type Graph, type NodeKinds } from "@workspace/flow-editor/model/workflow"
import { AssetFields } from "@/components/studio/new-asset/asset-fields"
import { InputsCard } from "@/components/studio/new-asset/inputs-card"
import { PlanCard } from "@/components/studio/new-asset/plan-card"
import {
  MODEL_CATEGORIES,
  type Choosing,
  type Saved,
  type Template,
} from "@/components/studio/new-asset/types"
import { useAssetCreation } from "@/components/studio/new-asset/use-asset-creation"
import { useWorkflowPlan } from "@/components/studio/new-asset/use-workflow-plan"
import { WorkflowChoices } from "@/components/studio/new-asset/workflow-choices"
import { takenBy } from "@/components/studio/new-asset/workflow-inputs"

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

  const { plan, usesRemote } = useWorkflowPlan(
    graph,
    remote,
    asset?.engine ?? engine
  )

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

  const { busy, ask, start } = useAssetCreation({
    reviseId,
    choice,
    name,
    category,
    engine,
    brief,
    meant,
    picture,
    asDefault,
    remote,
    graph,
    types,
    values,
  })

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
        <WorkflowChoices
          reviseId={reviseId}
          workflows={workflows}
          templates={templates}
          choose={choose}
        />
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
              <AssetFields
                assistant={assistant}
                name={name}
                setName={setName}
                category={category}
                setCategory={setCategory}
                engine={engine}
                setEngine={setEngine}
                brief={brief}
                setBrief={setBrief}
                meant={meant}
                setMeant={setMeant}
                asDefault={asDefault}
                setAsDefault={setAsDefault}
                setPicture={setPicture}
                busy={busy}
                ask={ask}
              />
            ) : null}
            {!assistant && graph && inputs.length ? (
              <InputsCard
                graph={graph}
                inputs={inputs}
                types={types}
                asset={asset}
                valueOf={valueOf}
                given={given}
                setGiven={setGiven}
              />
            ) : null}
          </div>
          {assistant ? null : (
            <PlanCard
              plan={plan}
              remote={remote}
              setRemote={setRemote}
              usesRemote={usesRemote}
              busy={busy}
              usable={usable}
              missing={missing}
              reviseId={reviseId}
              start={start}
            />
          )}
        </div>
      )}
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
