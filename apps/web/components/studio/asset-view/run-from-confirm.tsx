"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Confirm } from "@/components/studio/common"
import type { PlanRow, VersionRecord } from "@/lib/studio/types"

export function RunFromConfirm({
  runFrom,
  setRunFrom,
  rec,
  budget,
  setBudget,
  rerun,
}: {
  runFrom: PlanRow | null
  setRunFrom: (row: PlanRow | null) => void
  rec: VersionRecord | undefined
  budget: string
  setBudget: (budget: string) => void
  rerun: (stage: string) => Promise<void>
}) {
  const { t } = useTranslation("studio")
  return (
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
          <Label htmlFor="rerun-budget">{t("assetViewPage.rerunBudget")}</Label>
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
  )
}
