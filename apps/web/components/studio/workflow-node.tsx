"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  AudioLinesIcon,
  BoxIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  FileIcon,
  FileTextIcon,
  ImageIcon,
  PackageIcon,
  PlayIcon,
  StoreIcon,
  TypeIcon,
  WorkflowIcon,
  SquarePenIcon,
} from "lucide-react"
import {
  Handle,
  type Node,
  type NodeProps,
  Position,
  useUpdateNodeInternals,
} from "@xyflow/react"

import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import { EditorContext } from "@/components/studio/editor/editor-context"
import { NodeActions } from "@/components/studio/editor/node-actions"
import { NodeOptions } from "@/components/studio/editor/node-options"
import { NodeSettings } from "@/components/studio/editor/node-settings"
import { NodeTitle } from "@/components/studio/editor/node-title"
import { setMode } from "@/lib/studio/workflow-edit"
import { NoteCard } from "@/components/studio/editor/note-card"
import { RerouteCard } from "@/components/studio/editor/reroute-card"

import { useStudioFile, versionUrl } from "@/lib/studio/api"
import type { Artifact, Run, ValidationReport } from "@/lib/studio/types"
import type { GraphNode, NodeKind } from "@/lib/studio/workflow"
import { outputType } from "@/lib/studio/workflow-edit"
import { StatusBadge } from "./badges"
import { fileKind, GlbView } from "./file-preview"
import { DecideButtons } from "./gates"
import { CopiedFrom } from "@/components/studio/stage-state"
import { COLOUR, type Kind } from "@/components/studio/pipeline/kinds"
import { RunProgress, useLog } from "./run-view"
import { WaitingForYou } from "./waiting-for-you"
import type { NodeRun } from "./workflow-run"

export type EditorNode = Node<
  {
    node: GraphNode
    kind?: NodeKind
    inputs: Record<string, string>
    run?: NodeRun & {
      asset: string
      version: string
      onOpen: (path: string) => void
      onDecide: (stage: string, approve: boolean) => void
      onRead: () => void
    }
  },
  "node"
>

/** What the page around the canvas gives its nodes. */
export const CanvasContext = React.createContext<{
  /** Run a node and what feeds it. Absent while the workflow cannot run. */
  onRunTo?: (node: string) => void
  /** The run going on now, shown on the node it is at. */
  live?: { run: Run; onStop: () => void }
}>({})

// Port types that carry a mesh or a picture under a name of their own.
const AS: Record<string, Kind> = {
  json: "data",
  lod: "mesh",
  "web-mesh": "mesh",
  "mesh-file": "mesh",
  "sheet-prop": "mesh",
  mask: "image",
}

export const colour = (kind: string) => {
  const first = kind.split("|")[0]!
  if (/(report|check)$/.test(first)) return COLOUR.report
  return COLOUR[AS[first] ?? (first as Kind)] ?? COLOUR.other
}

/** By the first word of a node's type. */
const ICONS: Record<string, typeof BoxIcon> = {
  audio: AudioLinesIcon,
  basic: WorkflowIcon,
  engine: PackageIcon,
  export: PackageIcon,
  file: FileIcon,
  image: ImageIcon,
  market: StoreIcon,
  mask: ImageIcon,
  mesh: BoxIcon,
  rig: BoxIcon,
  sprite: ImageIcon,
  tile: ImageIcon,
  text: TypeIcon,
}

/** The colour a node goes by: of what it makes, or of what it takes. */
export const tintOf = (
  outputs: Record<string, string>,
  inputs: Record<string, string>
) => colour(Object.values(outputs)[0] ?? Object.values(inputs)[0] ?? "other")

function PortHandle({
  name,
  kind,
  side,
  top,
}: {
  name: string
  kind: string
  side: "target" | "source"
  /** Where on its row; in the middle when not said. */
  top?: number
}) {
  const left = side === "target"
  return (
    <Handle
      id={name}
      type={side}
      position={left ? Position.Left : Position.Right}
      style={{
        [left ? "left" : "right"]: -13,
        ...(top === undefined ? {} : { top }),
        width: 11,
        height: 11,
        border: `2px solid ${colour(kind)}`,
        background: colour(kind),
      }}
    />
  )
}

function Ports({
  ports,
  side,
}: {
  ports: Record<string, string>
  side: "target" | "source"
}) {
  const left = side === "target"
  return (
    <ul className={cn("grid content-start", !left && "justify-items-end")}>
      {Object.entries(ports).map(([name, kind]) => (
        <li
          key={name}
          className="relative font-mono text-xs leading-6 text-muted-foreground"
        >
          <PortHandle name={name} kind={kind} side={side} />
          {name}
        </li>
      ))}
    </ul>
  )
}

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
function Result({
  run,
  selected,
}: {
  run: NonNullable<EditorNode["data"]["run"]>
  selected: boolean
}) {
  const { t } = useTranslation("studio")
  const { live } = React.useContext(CanvasContext)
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

/** The colour of what passes through a reroute. */
function rerouted(editor: React.ContextType<typeof EditorContext>, id: string) {
  if (!editor) return colour("other")
  return colour(outputType(editor.graph, editor.kinds, id, "out") ?? "other")
}

export function EditorCard({
  id,
  data: { node, kind, inputs, run },
  selected,
}: NodeProps<EditorNode>) {
  // Ports come and go; the connections have to be told where they are.
  const { t } = useTranslation("studio")
  const { onRunTo } = React.useContext(CanvasContext)
  const editor = React.useContext(EditorContext)
  const measure = useUpdateNodeInternals()
  const [folded, setFolded] = React.useState<boolean>()
  const params = Object.keys(kind?.params ?? {})
  const shown = !!editor && params.length > 0 && !(folded ?? !editor.settings)
  const ports = Object.keys(inputs).join()
  React.useEffect(
    () => measure(id),
    [measure, id, ports, shown, selected, node.params]
  )
  const outputs = kind?.outputs ?? {}
  const tint = tintOf(outputs, inputs)
  // A setting's port sits beside its field while that is on screen, with the others when not.
  const beside = new Set(
    shown
      ? params.filter(
          (name) =>
            !(name in (kind?.inputs ?? {})) &&
            !(node.type === "agent.run" && name === "model")
        )
      : []
  )
  const listed = Object.fromEntries(
    Object.entries(inputs).filter(([name]) => !beside.has(name))
  )
  const Icon = ICONS[node.type.split(".")[0]!] ?? WorkflowIcon
  if (kind?.editor === "note")
    return <NoteCard node={node} selected={!!selected} />
  if (kind?.editor === "reroute")
    return <RerouteCard tint={rerouted(editor, id)} selected={!!selected} />
  return (
    <div
      className={cn(
        "w-64 rounded-xl border bg-card text-card-foreground shadow-sm",
        run?.status === "running" && "border-primary",
        (run?.status === "awaiting-approval" || run?.state?.waiting) &&
          "border-amber-500",
        (run?.status === "failed" || run?.status === "rejected") &&
          "border-destructive",
        selected && "border-primary ring-1 ring-primary",
        node.mode === "mute" && "opacity-50",
        node.mode === "bypass" && "border-dashed border-violet-500 opacity-70"
      )}
    >
      <div
        className="flex items-center gap-2 rounded-t-xl border-b px-3 py-2"
        style={{
          background: `color-mix(in oklab, ${tint} 14%, transparent)`,
        }}
      >
        <Icon className="size-4 shrink-0" style={{ color: tint }} />
        <span className="grid min-w-0 flex-1">
          <NodeTitle
            node={node}
            fallback={kind?.title ?? node.type}
            selected={!!selected}
          />
          <span className="truncate font-mono text-xs text-muted-foreground">
            {node.type}
          </span>
        </span>
        {params.length ? (
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("workflows.nodeSettings")}
            title={t("workflows.nodeSettings")}
            aria-expanded={shown}
            onClick={(e) => {
              e.stopPropagation()
              setFolded(shown)
            }}
          >
            {shown ? <ChevronDownIcon /> : <ChevronRightIcon />}
          </Button>
        ) : null}
        {kind?.subgraph ? (
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("workflows.openSubgraph")}
            title={t("workflows.openSubgraph")}
            onClick={(e) => {
              e.stopPropagation()
              editor?.open(kind.subgraph!)
            }}
          >
            <SquarePenIcon />
          </Button>
        ) : null}
        {onRunTo && !node.mode && !kind?.value ? (
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("workflows.runTo")}
            title={t("workflows.runTo")}
            onClick={(e) => {
              e.stopPropagation()
              onRunTo(id)
            }}
          >
            <PlayIcon />
          </Button>
        ) : null}
        <NodeActions node={node} kind={kind} />
      </div>
      {node.mode && editor ? (
        <div
          role="status"
          className="flex items-center gap-2 border-b bg-amber-500/15 px-3 py-1.5 text-xs font-medium"
        >
          <span className="flex-1">{t(`workflows.modes.${node.mode}`)}</span>
          <Button
            variant="outline"
            size="xs"
            className="nodrag nopan"
            onClick={(e) => {
              e.stopPropagation()
              editor.commit((g) => setMode(g, [id], undefined))
            }}
          >
            {t("workflows.turnOn")}
          </Button>
        </div>
      ) : null}
      {node.each ? (
        <div className="border-b bg-sky-500/10 px-3 py-1.5 text-xs">
          {t("workflows.eachItem", { port: node.each })}
        </div>
      ) : null}
      <div className="flex justify-between gap-2 p-3">
        <Ports ports={listed} side="target" />
        <Ports ports={outputs} side="source" />
      </div>
      {/* Above the settings: a decision that is waited for stays in view. */}
      {run ? <Result run={run} selected={!!selected} /> : null}
      {shown ? (
        <div className="nodrag grid cursor-default gap-2 border-t p-3">
          <NodeSettings
            graph={editor.graph}
            node={node}
            kinds={editor.kinds}
            commit={editor.commit}
            expanded={!!selected}
            handle={(name) =>
              beside.has(name) && inputs[name] ? (
                <PortHandle
                  name={name}
                  kind={inputs[name]}
                  side="target"
                  top={8}
                />
              ) : null
            }
          />
        </div>
      ) : null}
      {kind && (shown || selected) ? (
        <NodeOptions node={node} kind={kind} />
      ) : null}
    </div>
  )
}
