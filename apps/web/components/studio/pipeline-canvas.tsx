"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { MoreHorizontalIcon } from "lucide-react"
import {
  Background,
  Controls,
  type Edge,
  Handle,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import { cn } from "@workspace/ui/lib/utils"

import type {
  Approval,
  Artifact,
  PlanRow,
  StageState,
} from "@/lib/studio/types"
import { DecideButtons } from "./gates"
import { ApprovalChip, CopiedFrom, STAGE_ICON } from "./panels"

const WIDTH = 224
const COLUMN = WIDTH + 80
const GAP = 24
const PORT = 18

/** What a connection carries, and its colour. The labels on the ports say the same without it. */
export const COLOUR = {
  mesh: "#8b5cf6",
  image: "#f59e0b",
  report: "#94a3b8",
  data: "#0ea5e9",
  audio: "#10b981",
  other: "#a8a29e",
}
export type Kind = keyof typeof COLOUR

/** For a stage that has not run: what its port or the artifact it reads is called. */
const NAMED: Record<string, Kind> = {
  mesh: "mesh",
  raw: "mesh",
  shape: "mesh",
  image: "image",
  back: "image",
  left: "image",
  right: "image",
  mask: "image",
  picture: "image",
  picture_back: "image",
  report: "report",
  processing: "report",
  engine: "report",
  cameras: "data",
  audio: "audio",
}

/** The kind of a "<stage>:<artifact>": what was made says, else the names. */
function kindOf(
  ref: string,
  port: string,
  artifacts: Record<string, Artifact>
): Kind {
  const made = artifacts[ref]?.kind.split(".")[0]
  if (made && made in COLOUR) return made as Kind
  return NAMED[port] ?? NAMED[ref.split(":")[1]!] ?? "other"
}

type Port = { name: string; kind: Kind; wired: boolean }

/** Gates with something to read before deciding, which the Stages tab shows. */
const READ_FIRST = /^(request|change|download|build(-\d+)?)$/

type Actions = {
  /** Make this stage again, with what feeds it, and stop there. */
  onAgain: (stageId: string) => void
  /** Run what leads to this stage, and it, reusing what can be. */
  onUntil: (stageId: string) => void
  /** Don't reuse what this stage made so far. */
  onForget: (stageId: string) => void
}

type Picture = { name: string; path: string }

/** The pictures on a stage's card: none before it is done, unless a gate waits on it. */
function onCard(
  row: PlanRow,
  artifacts: Record<string, Artifact>,
  state: StageState | undefined,
  waits: boolean
) {
  return waits || state?.status === "completed"
    ? pictures(row, artifacts, waits)
    : []
}

/** The sounds on a stage's card: the first two of what it made. */
const heard = (row: PlanRow, artifacts: Record<string, Artifact>) =>
  Object.values(artifacts)
    .filter((a) => a.stage === row.id && a.kind.startsWith("audio."))
    .slice(0, 2)

/** What the stage drew; for a gate that waits before it, what it is about to be made from. */
function pictures(
  row: PlanRow,
  artifacts: Record<string, Artifact>,
  waits: boolean
): Picture[] {
  const refs: [string, string][] =
    waits && row.approval === "before"
      ? Object.entries(row.inputs ?? {})
      : Object.keys(artifacts)
          .filter((ref) => artifacts[ref]!.stage === row.id)
          .map((ref) => [ref.split(":")[1]!, ref])
  return refs.flatMap(([name, ref]) => {
    const art = artifacts[ref]
    return art?.kind.startsWith("image.") ? [{ name, path: art.path }] : []
  })
}

type Gates = {
  /** Where a file of the version is. */
  src: (path: string) => string
  onOpen: (path: string) => void
  onDecide: (stageId: string, approve: boolean) => void
  /** Show the Stages tab, for a gate that has to be read first. */
  onRead: () => void
}

type StageNode = Node<
  {
    row: PlanRow
    state?: StageState
    gate?: Approval
    inputs: Port[]
    outputs: Port[]
    /** Set while the stage waits for a person. */
    waiting?: Gates
    /** The sounds the stage made, to hear on its card. */
    sounds?: { path: string; url: string }[]
    /** What the card draws: what was made, or what a waiting gate decides on. */
    shown?: Gates & { pictures: Picture[] }
    actions?: Actions
  },
  "stage"
>

/** What a stage reads, by port. Packaging records no input, only the file it packs. */
function reads(row: PlanRow): [string, string][] {
  const wired = Object.entries(row.inputs ?? {})
  const main = row.params?.main
  // The port takes the file's own name, "mesh" say.
  return wired.length || typeof main !== "string"
    ? wired
    : [[main.split(":")[1]!, main]]
}

/** A column per step of the longest chain that leads to a stage; stages in the same column stack. */
function layout(
  plan: PlanRow[],
  artifacts: Record<string, Artifact>,
  stages: Record<string, StageState> | undefined,
  approvals: Approval[]
) {
  const depth = new Map<string, number>()
  const bottom = new Map<number, number>()
  const source = (ref: string) => ref.split(":")[0]!
  // A stage that records no input still runs after the one listed before it.
  const after = (row: PlanRow, i: number) => {
    const wired = Object.values(row.inputs ?? {}).map(source)
    return wired.length || i === 0 ? wired : [plan[i - 1]!.id]
  }
  const places = plan.map((row, i) => {
    const inputs: Port[] = reads(row).map(([name, ref]) => ({
      name,
      kind: kindOf(ref, name, artifacts),
      wired: true,
    }))
    const outputs = new Map<string, Port>()
    for (const other of plan)
      for (const [port, ref] of reads(other))
        if (source(ref) === row.id) {
          const name = ref.split(":")[1]!
          outputs.set(name, {
            name,
            kind: kindOf(ref, port, artifacts),
            wired: true,
          })
        }
    // A result nothing takes shows as a hollow port.
    for (const [ref, art] of Object.entries(artifacts)) {
      const name = ref.split(":")[1]!
      const kind = kindOf(ref, name, artifacts)
      if (
        art.stage === row.id &&
        !outputs.has(name) &&
        (kind === "mesh" || kind === "image" || kind === "audio")
      )
        outputs.set(name, { name, kind, wired: false })
    }
    const x = Math.max(
      0,
      ...after(row, i).map((id) => (depth.get(id) ?? -1) + 1)
    )
    const y = bottom.get(x) ?? 0
    depth.set(row.id, x)
    const waits = approvals.some(
      (a) => a.stage_id === row.id && a.state === "pending"
    )
    const drawn = onCard(row, artifacts, stages?.[row.id], waits).slice(0, 4)
    // The card's height: its text, a gate's badge, a copy's badge, its ports, its pictures and a
    // decision.
    const height =
      (waits ? 40 : 0) +
      Math.ceil(drawn.length / 2) * 104 +
      heard(row, artifacts).length * 36 +
      80 +
      (row.approval ? 24 : 0) +
      24 +
      PORT * Math.max(inputs.length, outputs.size)
    bottom.set(x, y + height + GAP)
    return {
      row,
      inputs,
      outputs: [...outputs.values()],
      position: { x: x * COLUMN, y },
    }
  })
  const edges: Edge[] = plan.flatMap((row, i) => {
    const data: Edge[] = reads(row)
      .filter(([, ref]) => depth.has(source(ref)))
      .map(([port, ref]) => ({
        id: `${ref}>${row.id}:${port}`,
        source: source(ref),
        sourceHandle: ref.split(":")[1],
        target: row.id,
        targetHandle: port,
        style: {
          stroke: COLOUR[kindOf(ref, port, artifacts)],
          strokeWidth: 2,
        },
      }))
    if (Object.keys(row.inputs ?? {}).length || i === 0) return data
    // Dashed: the order only, nothing handed over.
    return [
      ...data,
      {
        id: `${plan[i - 1]!.id}>${row.id}`,
        source: plan[i - 1]!.id,
        sourceHandle: "order",
        target: row.id,
        targetHandle: "order",
        style: { strokeDasharray: "4 4" },
      },
    ]
  })
  return { places, edges }
}

/** One side's ports, each with its handle on the card's edge. */
function Ports({ ports, side }: { ports: Port[]; side: "target" | "source" }) {
  const left = side === "target"
  return (
    <ul className={cn("grid content-start", !left && "justify-items-end")}>
      {ports.map((port) => (
        <li
          key={port.name}
          className="relative font-mono text-[10px] text-muted-foreground"
          style={{ height: PORT, lineHeight: `${PORT}px` }}
        >
          <Handle
            id={port.name}
            type={side}
            position={left ? Position.Left : Position.Right}
            style={{
              [left ? "left" : "right"]: -13,
              width: 9,
              height: 9,
              border: `2px solid ${COLOUR[port.kind]}`,
              background: port.wired ? COLOUR[port.kind] : "var(--card)",
            }}
          />
          {port.name}
        </li>
      ))}
    </ul>
  )
}

function StageCard({
  data: { row, state, gate, inputs, outputs, waiting, shown, sounds, actions },
}: NodeProps<StageNode>) {
  const { t } = useTranslation("studio")
  const status = state?.status ?? (row.skip_reason ? "skipped" : "pending")
  const why = state?.error ?? state?.reason ?? row.skip_reason
  return (
    <div
      className={cn(
        // A canvas nobody edits turns the pointer off on its nodes.
        "pointer-events-auto grid gap-1 rounded-lg border bg-card p-3 text-card-foreground shadow-sm",
        status === "awaiting-approval" && "border-amber-500",
        (status === "failed" || status === "rejected") && "border-destructive"
      )}
      style={{ width: WIDTH }}
      title={why}
    >
      <Handle
        id="order"
        type="target"
        position={Position.Left}
        style={{ top: 20, opacity: 0 }}
      />
      <div className="flex items-start gap-2 text-sm">
        <span className="pt-0.5">{STAGE_ICON[status]}</span>
        <span className="line-clamp-2 flex-1 font-medium">{row.title}</span>
        {actions ? (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="icon"
                  className="nodrag nopan -mt-1 -mr-1 size-6"
                />
              }
              aria-label={t("panels.nodeActions", { stage: row.title })}
            >
              <MoreHorizontalIcon />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-auto min-w-44">
              <DropdownMenuItem onClick={() => actions.onAgain(row.id)}>
                {t("panels.runNode")}
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => actions.onUntil(row.id)}>
                {t("panels.runUntil")}
              </DropdownMenuItem>
              {state?.cache ? (
                <DropdownMenuItem onClick={() => actions.onForget(row.id)}>
                  {t("panels.forgetNode")}
                </DropdownMenuItem>
              ) : null}
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null}
      </div>
      <span className="truncate font-mono text-xs text-muted-foreground">
        {row.provider_name ?? row.provider}
      </span>
      <CopiedFrom state={state} />
      {row.approval && gate ? (
        <ApprovalChip state={gate.state} when={row.approval} />
      ) : row.approval ? (
        <Badge variant="outline" className="text-[10px] text-muted-foreground">
          {t(
            row.approval === "before"
              ? "panels.asksApprovalBefore"
              : "panels.asksApprovalAfter"
          )}
        </Badge>
      ) : null}
      {inputs.length || outputs.length ? (
        <div className="flex justify-between gap-2">
          <Ports ports={inputs} side="target" />
          <Ports ports={outputs} side="source" />
        </div>
      ) : null}
      {shown ? (
        <div className="nodrag nopan grid grid-cols-2 gap-1 pt-1">
          {shown.pictures.slice(0, 4).map((picture) => (
            <button
              key={picture.path}
              type="button"
              className={cn(shown.pictures.length === 1 && "col-span-2")}
              onClick={() => shown.onOpen(picture.path)}
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- the version's own file, as it is */}
              <img
                src={shown.src(picture.path)}
                alt={t("assetViewPage.picture", { name: picture.name })}
                className="checker h-24 w-full rounded-md object-contain"
              />
            </button>
          ))}
        </div>
      ) : null}
      {sounds?.map((sound) => (
        <audio
          key={sound.path}
          controls
          preload="none"
          src={sound.url}
          className="nodrag nopan h-8 w-full"
        />
      ))}
      {waiting ? (
        <div className="nodrag nopan grid gap-2 pt-1">
          {READ_FIRST.test(row.id) ? (
            <Button size="sm" variant="outline" onClick={waiting.onRead}>
              {t("panels.readFirst")}
            </Button>
          ) : (
            <DecideButtons
              onDecide={(approve) => waiting.onDecide(row.id, approve)}
            />
          )}
        </div>
      ) : null}
      <Handle
        id="order"
        type="source"
        position={Position.Right}
        style={{ top: 20, opacity: 0 }}
      />
    </div>
  )
}

const NODE_TYPES = { stage: StageCard }

/** The same plan as `StageTimeline`, drawn as a graph. Nothing is edited here; a waiting gate is decided on its node. */
export function PipelineCanvas({
  plan,
  stages,
  approvals = [],
  artifacts = {},
  gates,
  actions,
}: {
  plan: PlanRow[]
  stages?: Record<string, StageState>
  approvals?: Approval[]
  /** What the version has made so far, which says what each connection carries. */
  artifacts?: Record<string, Artifact>
  /** Given, a waiting stage is decided on its node. */
  gates?: Gates
  /** Given for a workflow's version: run or forget a stage from its node. */
  actions?: Actions
}) {
  const { t } = useTranslation("studio")
  const { places, edges } = layout(plan, artifacts, stages, approvals)
  const nodes: StageNode[] = places.map(
    ({ row, position, inputs, outputs }) => {
      const gate = approvals.find((a) => a.stage_id === row.id)
      const drawn = onCard(
        row,
        artifacts,
        stages?.[row.id],
        gate?.state === "pending"
      )
      return {
        id: row.id,
        type: "stage",
        position,
        data: {
          row,
          inputs,
          outputs,
          state: stages?.[row.id],
          gate,
          // The request gate is not a node of the graph.
          actions: row.id === "request" ? undefined : actions,
          waiting: gate?.state === "pending" ? gates : undefined,
          sounds:
            gates &&
            heard(row, artifacts).map((a) => ({
              path: a.path,
              url: gates.src(a.path),
            })),
          shown:
            gates && drawn.length ? { ...gates, pictures: drawn } : undefined,
        },
      }
    }
  )
  return (
    <div
      role="group"
      aria-label={t("assetViewPage.canvasLabel")}
      className="h-[70vh] overflow-hidden rounded-lg border"
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        fitView
        // Small enough to see the shape, large enough to read; the rest is a drag away.
        fitViewOptions={{ minZoom: 0.6, maxZoom: 1 }}
        minZoom={0.2}
      >
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
