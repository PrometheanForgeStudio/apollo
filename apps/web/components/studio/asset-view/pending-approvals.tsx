"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { DecideButtons, type Deciding } from "@/components/studio/gates"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"
import { ApprovalEvidence } from "./approval-evidence"
import { GatePictures } from "./gate-pictures"

export function PendingApprovals({
  id,
  version,
  rec,
  pending,
  setGate,
}: {
  id: string
  version: string
  rec: VersionRecord
  pending: VersionRecord["approvals"]
  setGate: (gate: Deciding) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("assetViewPage.waitingDecision")}</CardTitle>
        <CardDescription>{t("assetViewPage.decisionHint")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {pending.map((a) => (
          <div key={a.stage_id} className="grid gap-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm">
                {a.stage_id}{" "}
                <span className="text-muted-foreground">({a.when})</span>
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
            <ApprovalEvidence
              id={id}
              version={version}
              rec={rec}
              stage={a.stage_id}
            />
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
  )
}
