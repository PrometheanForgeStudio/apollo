"use client"

import * as React from "react"
import Link from "next/link"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

import { Muted, PageTitle, Problem } from "@workspace/studio-web/ui"
import { LabForm, type LabTemplate } from "@/components/studio/lab-form"
import { useStudio } from "@workspace/studio-web/api"

/** One task to a screen: the guided templates, without the graph. */
export default function LabsPage() {
  const { t } = useTranslation("studio")
  const { data, error } = useStudio<{ templates: LabTemplate[] }>(
    "/workflow-templates"
  )
  const saved = useStudio<{ workflows: { id: string; label: string }[] }>(
    "/workflows"
  )
  const [open, setOpen] = React.useState<LabTemplate | null>(null)
  // The project's actions, made from skills, then the guided templates.
  const actions = (saved.data?.workflows ?? [])
    .filter((x) => x.id.startsWith("action-"))
    .map((x) => ({
      id: x.id,
      category: "other",
      title: x.label,
      description: t("labs.action"),
      from: `/workflows/${x.id}`,
    }))
  const labs: LabTemplate[] = [
    ...actions,
    ...(data?.templates ?? []).filter((x) => x.id.startsWith("guided-")),
  ]

  if (open)
    return (
      <div className="mx-auto grid w-full max-w-md gap-4">
        <Button
          variant="ghost"
          size="sm"
          className="justify-self-start"
          onClick={() => setOpen(null)}
        >
          <ArrowLeftIcon data-icon="inline-start" /> {t("labs.back")}
        </Button>
        <PageTitle title={open.title} description={open.description} />
        <LabForm key={open.id} template={open} />
      </div>
    )

  return (
    <div className="grid gap-4">
      <PageTitle
        title={t("labs.heading")}
        description={t("labs.description")}
      />
      <Problem error={error ?? saved.error} />
      {data && !labs.length ? <Muted>{t("labs.none")}</Muted> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {labs.map((lab) => (
          <Card key={lab.id} className="relative">
            <CardHeader>
              <CardTitle>
                <button
                  type="button"
                  className="text-left after:absolute after:inset-0"
                  onClick={() => setOpen(lab)}
                >
                  {lab.title}
                </button>
              </CardTitle>
              <CardDescription>{lab.description}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </div>
      <Muted>{t("labs.ask")}</Muted>
      <Muted>
        <Link href="/workflows/" className="underline">
          {t("labs.graphs")}
        </Link>
      </Muted>
    </div>
  )
}
