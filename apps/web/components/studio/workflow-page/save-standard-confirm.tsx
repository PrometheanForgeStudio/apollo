"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Confirm, done } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import { standard, WORKFLOW_ID, type Graph } from "@workspace/flow-editor/model/workflow"

export function SaveStandardConfirm({
  graph,
  naming,
  setNaming,
}: {
  graph: Graph
  /** The name being typed; null while closed. */
  naming: string | null
  setNaming: (naming: string | null) => void
}) {
  const { t } = useTranslation("studio")
  const standardId = (naming ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 55)
  return (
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
  )
}
