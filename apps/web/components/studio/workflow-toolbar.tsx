"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  HandIcon,
  LayoutGridIcon,
  MapIcon,
  Grid3x3Icon,
  MaximizeIcon,
  MousePointer2Icon,
  GroupIcon,
  PackageIcon,
  SlidersHorizontalIcon,
  PlayIcon,
  Redo2Icon,
  Undo2Icon,
  ZoomInIcon,
  ZoomOutIcon,
} from "lucide-react"
import { Panel, useReactFlow, useViewport } from "@xyflow/react"

import { Button } from "@workspace/ui/components/button"
import { Separator } from "@workspace/ui/components/separator"

import { NodePicker } from "@/components/studio/node-picker"
import type { Graph, NodeKinds } from "@/lib/studio/workflow"

export type Tool = "pan" | "select"

/** The whole graph, clear of the toolbar at its foot. */
export const FIT = {
  maxZoom: 1,
  padding: { top: "24px", right: "24px", bottom: "80px", left: "24px" },
} as const

function Icon({
  label,
  children,
  ...props
}: { label: string } & React.ComponentProps<typeof Button>) {
  return (
    <Button
      size="icon-sm"
      variant="ghost"
      aria-label={label}
      title={label}
      {...props}
    >
      {children}
    </Button>
  )
}

/** The editor's controls, floating at the foot of the canvas. */
export function WorkflowToolbar({
  graph,
  kinds,
  tool,
  onTool,
  onAdd,
  onUndo,
  onRedo,
  onArrange,
  onGroup,
  onSubgraph,
  settings,
  onSettings,
  map,
  onMap,
  snap,
  onSnap,
  onRun,
}: {
  graph: Graph
  kinds: NodeKinds
  tool: Tool
  onTool: (tool: Tool) => void
  onAdd: (type: string) => void
  /** Absent when there is nothing to take back or to bring again. */
  onUndo?: () => void
  onRedo?: () => void
  onArrange: () => void
  onGroup: () => void
  /** Absent while no node is selected. */
  onSubgraph?: () => void
  /** Whether nodes show their settings. */
  settings: boolean
  onSettings: () => void
  /** Whether the minimap is shown. */
  map: boolean
  onMap: () => void
  /** Whether nodes are placed on a grid. */
  snap: boolean
  onSnap: () => void
  /** Absent while the workflow cannot run. */
  onRun?: () => void
}) {
  const { t } = useTranslation("studio")
  const flow = useReactFlow()
  const { zoom } = useViewport()
  return (
    <Panel
      position="bottom-center"
      className="flex w-max max-w-[calc(100%-1rem)] flex-wrap items-center justify-center gap-1 rounded-xl border bg-card p-1.5 shadow-md"
    >
      <NodePicker graph={graph} kinds={kinds} onPick={onAdd} />
      <Separator orientation="vertical" className="h-6" />
      <Icon
        label={t("workflows.select")}
        variant={tool === "select" ? "secondary" : "ghost"}
        aria-pressed={tool === "select"}
        onClick={() => onTool("select")}
      >
        <MousePointer2Icon />
      </Icon>
      <Icon
        label={t("workflows.pan")}
        variant={tool === "pan" ? "secondary" : "ghost"}
        aria-pressed={tool === "pan"}
        onClick={() => onTool("pan")}
      >
        <HandIcon />
      </Icon>
      <Separator orientation="vertical" className="h-6" />
      <Icon label={t("workflows.undo")} onClick={onUndo} disabled={!onUndo}>
        <Undo2Icon />
      </Icon>
      <Icon label={t("workflows.redo")} onClick={onRedo} disabled={!onRedo}>
        <Redo2Icon />
      </Icon>
      <Icon label={t("workflows.arrange")} onClick={onArrange}>
        <LayoutGridIcon />
      </Icon>
      <Icon label={t("workflows.addGroup")} onClick={onGroup}>
        <GroupIcon />
      </Icon>
      <Icon
        label={t("workflows.makeSubgraph")}
        onClick={onSubgraph}
        disabled={!onSubgraph}
      >
        <PackageIcon />
      </Icon>
      <Icon
        label={t("workflows.settingsOnNodes")}
        variant={settings ? "secondary" : "ghost"}
        aria-pressed={settings}
        onClick={onSettings}
      >
        <SlidersHorizontalIcon />
      </Icon>
      <Icon
        label={t("workflows.snap")}
        variant={snap ? "secondary" : "ghost"}
        aria-pressed={snap}
        onClick={onSnap}
      >
        <Grid3x3Icon />
      </Icon>
      <Icon
        label={t("workflows.minimap")}
        variant={map ? "secondary" : "ghost"}
        aria-pressed={map}
        onClick={onMap}
      >
        <MapIcon />
      </Icon>
      <Separator orientation="vertical" className="h-6" />
      <Icon label={t("workflows.zoomOut")} onClick={() => flow.zoomOut()}>
        <ZoomOutIcon />
      </Icon>
      <span className="w-10 text-center text-xs tabular-nums">
        {Math.round(zoom * 100)}%
      </span>
      <Icon label={t("workflows.zoomIn")} onClick={() => flow.zoomIn()}>
        <ZoomInIcon />
      </Icon>
      <Icon label={t("workflows.fit")} onClick={() => flow.fitView(FIT)}>
        <MaximizeIcon />
      </Icon>
      <Separator orientation="vertical" className="h-6" />
      <Button size="sm" onClick={onRun} disabled={!onRun}>
        <PlayIcon data-icon="inline-start" /> {t("workflows.run")}
      </Button>
    </Panel>
  )
}
