"use client"

import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"
import { StartCard } from "./start-card"
import type { Choosing, Saved, Template } from "./types"

export function WorkflowChoices({
  reviseId,
  workflows,
  templates,
  choose,
}: {
  reviseId: string | null
  workflows: { workflows: Saved[] } | undefined
  templates: Template[]
  choose: (next: Choosing) => void
}) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  return (
    <>
      {reviseId ? (
        <StartCard
          title={t("newAssetPage.assetWorkflow")}
          description={t("newAssetPage.assetWorkflowHint")}
          action={t("workflows.useAction")}
          label={t("workflows.use", {
            name: t("newAssetPage.assetWorkflow"),
          })}
          onUse={() => router.push(`/workflows/edit/?asset=${reviseId}`)}
        />
      ) : (
        <StartCard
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
              <StartCard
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
          <StartCard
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
  )
}
