"use client"

import { useTranslation } from "react-i18next"

import { Approvals, type Approvable } from "@/components/studio/approvals"

type ComfyWorkflow = Approvable & {
  classes: string[]
  models: string[]
}

/** ComfyUI workflows. One runs in ComfyUI only after a person approved this exact file. */
export function ComfyWorkflows() {
  const { t } = useTranslation("studio")
  return (
    <Approvals<ComfyWorkflow>
      endpoint="/comfy-workflows"
      listKey="workflows"
      heading={t("comfy.heading")}
      none={t("comfy.none")}
      description={t("comfy.approveDescription")}
      summary={(workflow) => workflow.models.join(", ")}
      details={(workflow) => (
        <ul className="max-h-40 overflow-y-auto">
          {[...workflow.classes, ...workflow.models].map((name) => (
            <li key={name}>
              <code>{name}</code>
            </li>
          ))}
        </ul>
      )}
    />
  )
}
