"use client"

import { WorkflowIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { TabsContent } from "@workspace/ui/components/tabs"
import { Muted } from "@workspace/studio-web/ui"
import { type Deciding } from "@/components/studio/gates"
import { PipelineCanvas } from "@/components/studio/pipeline-canvas"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"

export function WorkflowTab({
  id,
  version,
  rec,
  running,
  editWorkflow,
  runTo,
  forget,
  onOpenFile,
  onDecide,
  onRead,
}: {
  id: string
  version: string
  rec: VersionRecord
  running: boolean | undefined
  editWorkflow: () => void
  runTo: (stage: string, again: boolean) => void
  forget: (stage: string) => void
  onOpenFile: (path: string) => void
  onDecide: (gate: Deciding) => void
  onRead: () => void
}) {
  const { t } = useTranslation("studio")
  return (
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
            onOpen: onOpenFile,
            onDecide: (stage, approve) =>
              onDecide({ asset: id, version, stage, approve }),
            onRead,
          }}
        />
      ) : (
        <Muted>{t("assetViewPage.waitingRun")}</Muted>
      )}
    </TabsContent>
  )
}
