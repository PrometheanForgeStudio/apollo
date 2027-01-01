"use client"

import * as React from "react"
import Link from "next/link"
import { Trans, useTranslation } from "react-i18next"

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

import { Muted, PageTitle, Problem } from "@workspace/studio-web/ui"
import {
  DecideButtons,
  DecideDialog,
  type Deciding,
  type Evidence,
} from "@workspace/studio-web/reviews/gates"
import { assetHref, useStudio } from "@workspace/studio-web/api"
import type { Gate } from "@workspace/studio-web/types/reviews"

/** Every gate that waits for a person. */
export function Reviews({ evidence }: { evidence: Evidence }) {
  const { t } = useTranslation("studioWeb")
  const { data, error, reload } = useStudio<{ pending: Gate[] }>(
    "/reviews",
    5000
  )
  const [gate, setGate] = React.useState<Deciding | null>(null)
  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("reviewsPage.title")}
        description={t("reviewsPage.description")}
      />
      <Problem error={error} />
      {data?.pending.length === 0 ? (
        <Muted>{t("reviewsPage.empty")}</Muted>
      ) : null}
      {data?.pending.map((g) => (
        <Card key={`${g.asset}/${g.version}/${g.stage_id}`}>
          <CardHeader>
            <CardTitle className="text-sm">
              {g.asset_name} · {g.version}
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm">
              <Trans
                t={t}
                i18nKey="reviewsPage.stageGate"
                values={{ stage: g.stage_id, when: g.when }}
                components={{ code: <span className="font-mono" /> }}
              />{" "}
              <Link
                href={assetHref(g.asset, { v: g.version })}
                className="underline underline-offset-4"
              >
                {t("reviewsPage.lookFirst")}
              </Link>
            </p>
            <DecideButtons
              onDecide={(approve) =>
                setGate({
                  asset: g.asset,
                  version: g.version,
                  stage: g.stage_id,
                  approve,
                })
              }
            />
          </CardContent>
        </Card>
      ))}
      <DecideDialog
        gate={gate}
        evidence={evidence}
        onClose={() => setGate(null)}
        onDecided={reload}
      />
    </div>
  )
}
