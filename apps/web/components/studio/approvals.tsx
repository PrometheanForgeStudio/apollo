"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"

import { Confirm, Muted, Problem } from "@workspace/studio-web/ui"
import { studio, useStudio } from "@workspace/studio-web/api"

export type Approvable = {
  name: string
  path: string
  hash: string
  approved: boolean
  problem: string
}

/** Things of a folder that run only after a person approved them as they are. */
export function Approvals<T extends Approvable>({
  endpoint,
  listKey,
  heading,
  none,
  description,
  summary,
  details,
}: {
  endpoint: string
  listKey: string
  heading: string
  none: string
  description: string
  summary: (item: T) => string
  details: (item: T) => React.ReactNode
}) {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<Record<string, T[]>>(
    endpoint,
    10000
  )
  const [approving, setApproving] = React.useState<T | null>(null)
  const items = data?.[listKey]

  return (
    <>
      <h2 className="font-medium">{heading}</h2>
      <Problem error={error} />
      {items && !items.length ? <Muted>{none}</Muted> : null}
      {items?.map((item) => (
        <Card key={item.name}>
          <CardContent className="flex flex-wrap items-center gap-3">
            <span className="font-medium">{item.name}</span>
            <Badge variant={item.approved ? "secondary" : "outline"}>
              {t(
                item.approved ? "nodePacks.approved" : "nodePacks.notApproved"
              )}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {summary(item)}
            </span>
            {item.approved ? (
              <Button
                variant="ghost"
                size="sm"
                className="ml-auto"
                onClick={async () => {
                  await studio(`${endpoint}/${item.name}/revoke`, {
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
                disabled={!!item.problem}
                onClick={() => setApproving(item)}
              >
                {t("nodePacks.approve")}
              </Button>
            )}
            {item.problem ? (
              <p className="w-full text-sm text-destructive">{item.problem}</p>
            ) : null}
          </CardContent>
        </Card>
      ))}
      <Confirm
        open={!!approving}
        title={t("nodePacks.approveTitle", { name: approving?.name ?? "" })}
        description={description}
        action={t("nodePacks.approve")}
        onConfirm={async () => {
          await studio(`${endpoint}/${approving!.name}/approve`, {
            method: "POST",
            body: { hash: approving!.hash },
          })
          reload()
        }}
        onClose={() => setApproving(null)}
      >
        <div className="grid gap-1 text-sm">
          <code className="break-all">{approving?.path}</code>
          {approving ? details(approving) : null}
        </div>
      </Confirm>
    </>
  )
}
