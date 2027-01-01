"use client"

import * as React from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import { Muted, Problem } from "@workspace/studio-web/ui"
import { FileDialog, type Shown } from "@workspace/studio-web/files/file-preview"
import { DecideDialog, type Deciding } from "@/components/studio/gates"
import type { Comparison } from "@workspace/viewer/glb-view"
import type { Draft } from "@workspace/studio-web/types/reviews"
import { RunView } from "@/components/studio/run-view"
import { useStudio, versionUrl } from "@workspace/studio-web/api"
import type { Note, PlanRow } from "@/lib/studio/types"
import { AssetHeader } from "@/components/studio/asset-view/asset-header"
import { DeleteConfirm } from "@workspace/studio-web/assets/delete-confirm"
import { DetailTabs } from "@/components/studio/asset-view/detail-tabs"
import { ResultCard } from "@/components/studio/asset-view/result-card"
import { RunFromConfirm } from "@/components/studio/asset-view/run-from-confirm"
import { SideColumn } from "@/components/studio/asset-view/side-column"
import { useAssetVersions } from "@/components/studio/asset-view/use-asset-versions"
import { useModelViewer } from "@/components/studio/asset-view/use-model-viewer"
import { useVersionActions } from "@/components/studio/asset-view/use-version-actions"
import { mainGlb } from "@/components/studio/asset-view/utils"
import { VersionList } from "@workspace/studio-web/assets/version-list"
import { VersionSummary } from "@workspace/studio-web/assets/version-summary"
import { WorkflowTab } from "@/components/studio/asset-view/workflow-tab"

function Asset({ id }: { id: string }) {
  const { t } = useTranslation("studio")
  const {
    run,
    setRun,
    setPicked,
    asset,
    error,
    reload,
    version,
    against,
    setAgainst,
    mode,
    setMode,
    running,
    rec,
    reloadVersion,
    otherRec,
  } = useAssetVersions(id)
  const [opened, setOpened] = React.useState<Shown | null>(null)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  const [deleting, setDeleting] = React.useState(false)
  const [runFrom, setRunFrom] = React.useState<PlanRow | null>(null)
  const [budget, setBudget] = React.useState("")
  const [dest, setDest] = React.useState("")
  const [draft, setDraft] = React.useState<Draft | null>(null)
  const [view, setView] = React.useState("stages")
  const { data: notes, reload: reloadNotes } = useStudio<Note[]>(
    `/assets/${id}/notes`,
    4000
  )
  const viewer = useModelViewer({
    id,
    version,
    asset,
    notes,
    draft,
    setDraft,
    setPicked,
    setAgainst,
    setMode,
  })

  const refresh = React.useCallback(() => {
    reload()
    reloadVersion()
  }, [reload, reloadVersion])
  const { resume, rerun, editWorkflow, runTo, forget, makeCurrent, disclose } =
    useVersionActions({
      id,
      version,
      asset,
      rec,
      budget,
      setBudget,
      dest,
      setRun,
      setPicked,
      refresh,
    })

  if (error && !asset) return <Problem error={error} />
  if (!asset) return <Muted>{t("assetViewPage.loading")}</Muted>

  const file = (path: string): Shown => ({
    name: path,
    url: versionUrl(id, version, path),
  })
  const status = rec?.interrupted ? "interrupted" : (rec?.status ?? "planned")
  const pending = rec?.approvals.filter((a) => a.state === "pending") ?? []
  // A version waiting on a decision has nothing to resume yet.
  const resumable =
    rec &&
    ["failed", "cancelled", "interrupted", "awaiting-approval"].includes(
      status
    ) &&
    !pending.length &&
    !rec.error?.startsWith("plan:")
  const glb = mainGlb(rec)
  const otherGlb = mainGlb(otherRec)
  const compare: Comparison | undefined =
    glb && otherGlb && against !== version
      ? {
          src: versionUrl(id, against, otherGlb.path),
          labels: [version, against],
          mode,
        }
      : undefined
  const raw =
    rec &&
    Object.values(rec.artifacts).find(
      (a) => a.stage === "source" && a.kind === "mesh.glb"
    )
  const packaged = rec
    ? Object.values(rec.artifacts).filter((a) => a.stage === "package")
    : []

  const openFile = (path: string) => setOpened(file(path))
  const openVersion = (v: string) => {
    setPicked(v)
    setDraft(null)
  }

  return (
    <div className="flex flex-col gap-4">
      <AssetHeader
        id={id}
        asset={asset}
        version={version}
        rec={rec}
        resumable={!!resumable}
        resume={resume}
        onDelete={() => setDeleting(true)}
        reload={reload}
      />

      {run ? <RunView key={run} id={run} compact onFinished={refresh} /> : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[220px_minmax(0,1fr)]">
        <VersionList asset={asset} version={version} onOpen={openVersion} />

        {rec ? (
          <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4">
            <VersionSummary rec={rec} status={status} />

            <Tabs
              value={view}
              onValueChange={(v) => setView(String(v))}
              className="min-w-0 gap-4"
            >
              <TabsList>
                <TabsTrigger value="stages">
                  {t("assetViewPage.stages")}
                </TabsTrigger>
                <TabsTrigger value="workflow">
                  {t("assetViewPage.workflow")}
                </TabsTrigger>
              </TabsList>
              <WorkflowTab
                id={id}
                version={version}
                rec={rec}
                running={running}
                editWorkflow={editWorkflow}
                runTo={runTo}
                forget={forget}
                onOpenFile={openFile}
                onDecide={setGate}
                onRead={() => setView("stages")}
              />
              <TabsContent value="stages">
                <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
                  <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4">
                    <ResultCard
                      id={id}
                      version={version}
                      asset={asset}
                      rec={rec}
                      otherRec={otherRec}
                      glb={glb}
                      otherGlb={otherGlb}
                      status={status}
                      against={against}
                      setAgainst={setAgainst}
                      mode={mode}
                      setMode={setMode}
                      compare={compare}
                      raw={raw}
                      viewer={viewer}
                      draft={draft}
                      setDraft={setDraft}
                      setRun={setRun}
                      makeCurrent={makeCurrent}
                      onOpenFile={openFile}
                    />
                    <DetailTabs
                      id={id}
                      version={version}
                      asset={asset}
                      rec={rec}
                      glb={glb}
                      status={status}
                      notes={notes}
                      reloadNotes={reloadNotes}
                      setRun={setRun}
                      openVersion={openVersion}
                      onOpenFile={openFile}
                      packaged={packaged}
                      file={file}
                      dest={dest}
                      setDest={setDest}
                      disclose={disclose}
                    />
                  </div>
                  <SideColumn
                    id={id}
                    version={version}
                    asset={asset}
                    rec={rec}
                    glb={glb}
                    status={status}
                    running={running}
                    pending={pending}
                    notes={notes}
                    reloadNotes={reloadNotes}
                    draft={draft}
                    setDraft={setDraft}
                    setPicked={setPicked}
                    setAgainst={setAgainst}
                    setRun={setRun}
                    setGate={setGate}
                    setRunFrom={setRunFrom}
                    reload={reload}
                    onOpenFile={openFile}
                  />
                </div>
              </TabsContent>
            </Tabs>
          </div>
        ) : null}
      </div>

      <FileDialog file={opened} onClose={() => setOpened(null)} />
      <RunFromConfirm
        runFrom={runFrom}
        setRunFrom={setRunFrom}
        rec={rec}
        budget={budget}
        setBudget={setBudget}
        rerun={rerun}
      />
      <DecideDialog
        gate={gate}
        onClose={() => setGate(null)}
        onDecided={(next) => {
          if (next) setRun(next.id)
          refresh()
        }}
      />
      <DeleteConfirm
        id={id}
        asset={asset}
        open={deleting}
        description={t("assetViewPage.deleteDescription", { id: asset.id })}
        onClose={() => setDeleting(false)}
      />
    </div>
  )
}

function FromQuery() {
  const { t } = useTranslation("studio")
  const id = useSearchParams().get("id")
  return id ? (
    <Asset key={id} id={id} />
  ) : (
    <Link href="/assets/" className="underline">
      {t("assetViewPage.pickAsset")}
    </Link>
  )
}

export default function AssetPage() {
  return (
    <React.Suspense>
      <FromQuery />
    </React.Suspense>
  )
}
