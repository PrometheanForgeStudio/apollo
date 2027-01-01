"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { BoxIcon, FileTextIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import { useStudioFile, versionUrl } from "@workspace/studio-web/api"
import type { Artifact, Run, ValidationReport } from "@/lib/studio/types"
import { StatusBadge } from "@workspace/studio-web/assets/badges"
import { fileKind, GlbView } from "@workspace/studio-web/files/file-preview"
import { DecideButtons } from "./gates"
import { RunProgress } from "@workspace/studio-web/runs/progress"
import { useLog } from "./run-view"
import { CopiedFrom } from "./stage-state"
import { WaitingForYou } from "@workspace/studio-web/chat/waiting-for-you"
import type { NodeRun } from "./workflow-run"

/** What the run being shown made of a node, and what can be done about it. */
export type ShownRun = NodeRun & {
  asset: string
  version: string
  onOpen: (path: string) => void
  onDecide: (stage: string, approve: boolean) => void
  onRead: () => void
}

export type LiveRun = { run: Run; onStop: () => void }

/** How far the run is and what it says, on the node it is at. */
function Live({ run, onStop }: { run: Run; onStop: () => void }) {
  const { t } = useTranslation("studio")
  const log = useLog(run.id, "started")
  const last = log.trimEnd().split("\n").slice(-4).join("\n")
  return (
    <div className="grid gap-2">
      <RunProgress run={run} className="w-full" />
      {last ? (
        <pre className="nowheel max-h-24 overflow-auto rounded-md bg-muted/40 p-2 font-mono text-[10px] break-all whitespace-pre-wrap">
          {last}
        </pre>
      ) : null}
      <Button size="sm" variant="destructive" onClick={onStop}>
        {t("runView.stop")}
      </Button>
    </div>
  )
}

/** A file that is opened to be seen. A check's report says on the button's line how it went. */
function Made({
  art,
  url,
  onOpen,
}: {
  art: Artifact
  url: string
  onOpen: () => void
}) {
  const { t } = useTranslation("studio")
  const report = useStudioFile<Partial<ValidationReport>>(
    art.kind.startsWith("report.") ? url : null
  )
  const counts = report?.counts
  const file = art.path.split("/").pop()!
  return (
    <div className="grid min-w-0 gap-1">
      <Button
        size="sm"
        variant="outline"
        className="min-w-0 justify-start"
        title={art.name}
        onClick={onOpen}
      >
        {fileKind(file) === "model" ? (
          <BoxIcon data-icon="inline-start" />
        ) : (
          <FileTextIcon data-icon="inline-start" />
        )}
        <span className="truncate">{file}</span>
      </Button>
      {counts ? (
        <p
          className={cn(
            "text-xs text-muted-foreground",
            !report.passed && "text-destructive"
          )}
        >
          {t("panels.errors", { count: counts.error })} ·{" "}
          {t("panels.warnings", { count: counts.warning })}
        </p>
      ) : null}
    </div>
  )
}

/** What the last run of this node made, and the decision it waits for. */
export function NodeRunPanel({
  run,
  selected,
  live,
}: {
  run: ShownRun
  selected: boolean
  /** The run going on now, shown on the node it is at. */
  live?: LiveRun
}) {
  const { t } = useTranslation("studio")
  const url = (path: string) => versionUrl(run.asset, run.version, path)
  // Browsers draw neither TGA nor TIFF: those stay in the file list.
  const pictures = run.made
    .filter((a) => /^image\.(?!tga|tiff)/.test(a.kind))
    .slice(0, 4)
  const sounds = run.made.filter((a) => a.kind.startsWith("audio.")).slice(0, 2)
  const meshes = run.made.filter((a) => a.kind === "mesh.glb")
  // One model is drawn: the node's own, over what it was made from.
  const mesh = meshes.find((a) => a.name === "mesh") ?? meshes[0]
  const drawn = mesh && (selected || run.gate) ? mesh : undefined
  const files = run.made.filter(
    (a) => a !== drawn && !pictures.includes(a) && !sounds.includes(a)
  )
  return (
    <div className="nodrag grid gap-2 border-t p-3">
      <span className="flex flex-wrap items-center gap-1">
        <StatusBadge status={run.status} />
        <CopiedFrom state={run.state} />
      </span>
      {run.status === "running" && live ? <Live {...live} /> : null}
      {run.status === "running" && run.state?.waiting ? (
        <WaitingForYou chat={run.state.waiting.chat} />
      ) : null}
      {run.state?.error ? (
        <p className="line-clamp-3 text-xs break-words text-destructive">
          {run.state.error}
        </p>
      ) : null}
      {run.gate?.readFirst ? (
        <Button size="sm" variant="outline" onClick={run.onRead}>
          {t("panels.readFirst")}
        </Button>
      ) : run.gate ? (
        <DecideButtons
          onDecide={(approve) => run.onDecide(run.gate!.stage, approve)}
        />
      ) : null}
      {pictures.length ? (
        <div className="grid grid-cols-2 gap-1">
          {pictures.map((art) => (
            <button
              key={art.path}
              type="button"
              className={cn(pictures.length === 1 && "col-span-2")}
              onClick={() => run.onOpen(art.path)}
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- the run's own file, as it is */}
              <img
                src={url(art.path)}
                alt={t("assetViewPage.picture", { name: art.name })}
                className="checker h-24 w-full rounded-md object-contain"
              />
            </button>
          ))}
        </div>
      ) : null}
      {sounds.map((art) => (
        <audio
          key={art.path}
          controls
          preload="none"
          src={url(art.path)}
          className="h-8 w-full"
        />
      ))}
      {/* A browser draws only so many models at once: the ones being looked at. */}
      {drawn ? (
        <div className="nowheel">
          <GlbView src={url(drawn.path)} className="aspect-square" />
        </div>
      ) : null}
      {files.length ? (
        <div className="nowheel grid max-h-48 gap-1 overflow-y-auto">
          {files.map((art) => (
            <Made
              key={art.path}
              art={art}
              url={url(art.path)}
              onOpen={() => run.onOpen(art.path)}
            />
          ))}
        </div>
      ) : null}
    </div>
  )
}
