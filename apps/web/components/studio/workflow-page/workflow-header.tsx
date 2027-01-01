"use client"

import Link from "next/link"
import {
  CopyPlusIcon,
  DownloadIcon,
  ListPlusIcon,
  SaveIcon,
  SparklesIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { openAssistant } from "@/components/assistant/panel"
import { useAuth } from "@workspace/app-shell/auth-provider"
import { PageTitle } from "@workspace/studio-web/ui"
import { assetHref } from "@workspace/studio-web/api"
import { type Graph } from "@workspace/flow-editor/model/workflow"

export function WorkflowHeader({
  graph,
  own,
  dirty,
  runnable,
  download,
  save,
  onSaveStandard,
  onBatch,
}: {
  graph: Graph
  own: string
  dirty: boolean
  runnable: boolean
  download: () => void
  save: () => void
  onSaveStandard: () => void
  onBatch: () => void
}) {
  const { t } = useTranslation("studio")
  const { user } = useAuth()
  return (
    <PageTitle title={graph.label ?? graph.id} description={graph.id}>
      <Button
        variant="outline"
        render={<Link href={own ? assetHref(own) : "/workflows/"} />}
        nativeButton={false}
      >
        {own ? t("workflows.openAsset") : t("workflows.all")}
      </Button>
      {user.is_admin ? (
        <Button variant="outline" onClick={openAssistant}>
          <SparklesIcon data-icon="inline-start" />{" "}
          {t("workflows.askAssistant")}
        </Button>
      ) : null}
      <Button variant="outline" onClick={download}>
        <DownloadIcon data-icon="inline-start" /> {t("workflows.export")}
      </Button>
      {own ? (
        <Button variant="outline" onClick={onSaveStandard}>
          <CopyPlusIcon data-icon="inline-start" />{" "}
          {t("workflows.saveStandard")}
        </Button>
      ) : (
        <Button variant="outline" onClick={onBatch} disabled={!runnable}>
          <ListPlusIcon data-icon="inline-start" /> {t("workflows.batch")}
        </Button>
      )}
      <Button variant="outline" onClick={save} disabled={!dirty}>
        <SaveIcon data-icon="inline-start" /> {t("workflows.save")}
      </Button>
    </PageTitle>
  )
}
