"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"

import { Confirm, Muted, Problem } from "@/components/studio/common"
import { studio, useStudio } from "@/lib/studio/api"

type Pack = {
  name: string
  path: string
  hash: string
  files: string[]
  nodes: string[]
  licence: string
  approved: boolean
  problem: string
}

/** Custom node packs. Their code runs only after a person approved these exact files. */
export function NodePacks() {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<{ packs: Pack[] }>(
    "/node-packs",
    10000
  )
  const [approving, setApproving] = React.useState<Pack | null>(null)

  return (
    <>
      <h2 className="font-medium">{t("nodePacks.heading")}</h2>
      <Problem error={error} />
      {data && !data.packs.length ? <Muted>{t("nodePacks.none")}</Muted> : null}
      {data?.packs.map((pack) => (
        <Card key={pack.name}>
          <CardContent className="flex flex-wrap items-center gap-3">
            <span className="font-medium">{pack.name}</span>
            <Badge variant={pack.approved ? "secondary" : "outline"}>
              {t(
                pack.approved ? "nodePacks.approved" : "nodePacks.notApproved"
              )}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {pack.nodes.join(", ")}
            </span>
            {pack.approved ? (
              <Button
                variant="ghost"
                size="sm"
                className="ml-auto"
                onClick={async () => {
                  await studio(`/node-packs/${pack.name}/revoke`, {
                    method: "POST",
                  })
                  reload()
                }}
              >
                {t("nodePacks.revoke")}
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                className="ml-auto"
                disabled={!!pack.problem}
                onClick={() => setApproving(pack)}
              >
                {t("nodePacks.approve")}
              </Button>
            )}
            {pack.problem ? (
              <p className="w-full text-sm text-destructive">{pack.problem}</p>
            ) : null}
          </CardContent>
        </Card>
      ))}
      <Confirm
        open={!!approving}
        title={t("nodePacks.approveTitle", { name: approving?.name ?? "" })}
        description={t("nodePacks.approveDescription")}
        action={t("nodePacks.approve")}
        onConfirm={async () => {
          await studio(`/node-packs/${approving!.name}/approve`, {
            method: "POST",
            body: { hash: approving!.hash },
          })
          reload()
        }}
        onClose={() => setApproving(null)}
      >
        <div className="grid gap-1 text-sm">
          <code className="break-all">{approving?.path}</code>
          <ul className="max-h-40 overflow-y-auto">
            {approving?.files.map((file) => (
              <li key={file}>
                <code>{file}</code>
              </li>
            ))}
          </ul>
          <span className="text-muted-foreground">
            {t("nodePacks.licence", { licence: approving?.licence ?? "" })}
          </span>
        </div>
      </Confirm>
    </>
  )
}
