"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Panel, useReactFlow, useViewport } from "@xyflow/react"
import {
  Grid3x3Icon,
  GroupIcon,
  HandIcon,
  LayoutGridIcon,
  MapIcon,
  MaximizeIcon,
  MousePointer2Icon,
  Redo2Icon,
  Undo2Icon,
  ZoomInIcon,
  ZoomOutIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Separator } from "@workspace/ui/components/separator"

import { FIT, type Tool } from "@workspace/flow/canvas"

/** An icon button with its name as its tooltip. */
export function ToolbarButton({
  label,
  pressed,
  children,
  ...props
}: { label: string; pressed?: boolean } & React.ComponentProps<
  typeof Button
>) {
  return (
    <Button
      size="icon-sm"
      variant={pressed ? "secondary" : "ghost"}
      aria-label={label}
      aria-pressed={pressed}
      title={label}
      {...props}
    >
      {children}
    </Button>
  )
}

const Divider = () => <Separator orientation="vertical" className="h-6" />

/** The editor's controls, floating at the foot of the canvas. A control whose handler is not given is left out. */
export function FlowToolbar({
  start,
  actions,
  toggles,
  end,
  tool,
  onTool,
  onUndo,
  onRedo,
  onArrange,
  onGroup,
  snap,
  onSnap,
  map,
  onMap,
}: {
  /** The app's own controls: before everything, after the editing ones, before the view ones and at the end. */
  start?: React.ReactNode
  actions?: React.ReactNode
  toggles?: React.ReactNode
  end?: React.ReactNode
  tool?: Tool
  onTool?: (tool: Tool) => void
  /** Undo and redo are greyed when there is nothing to take back or to bring again. */
  onUndo?: () => void
  onRedo?: () => void
  onArrange?: () => void
  onGroup?: () => void
  snap?: boolean
  onSnap?: () => void
  map?: boolean
  onMap?: () => void
}) {
  const { t } = useTranslation("flow")
  const flow = useReactFlow()
  const { zoom } = useViewport()
  return (
    <Panel
      position="bottom-center"
      className="flex w-max max-w-[calc(100%-1rem)] flex-wrap items-center justify-center gap-1 rounded-xl border bg-card p-1.5 shadow-md"
    >
      {start ? (
        <>
          {start}
          <Divider />
        </>
      ) : null}
      {onTool ? (
        <>
          <ToolbarButton
            label={t("select")}
            pressed={tool === "select"}
            onClick={() => onTool("select")}
          >
            <MousePointer2Icon />
          </ToolbarButton>
          <ToolbarButton
            label={t("pan")}
            pressed={tool === "pan"}
            onClick={() => onTool("pan")}
          >
            <HandIcon />
          </ToolbarButton>
          <Divider />
        </>
      ) : null}
      <ToolbarButton label={t("undo")} onClick={onUndo} disabled={!onUndo}>
        <Undo2Icon />
      </ToolbarButton>
      <ToolbarButton label={t("redo")} onClick={onRedo} disabled={!onRedo}>
        <Redo2Icon />
      </ToolbarButton>
      {onArrange ? (
        <ToolbarButton label={t("arrange")} onClick={onArrange}>
          <LayoutGridIcon />
        </ToolbarButton>
      ) : null}
      {onGroup ? (
        <ToolbarButton label={t("addGroup")} onClick={onGroup}>
          <GroupIcon />
        </ToolbarButton>
      ) : null}
      {actions}
      {toggles}
      {onSnap ? (
        <ToolbarButton label={t("snap")} pressed={!!snap} onClick={onSnap}>
          <Grid3x3Icon />
        </ToolbarButton>
      ) : null}
      {onMap ? (
        <ToolbarButton label={t("minimap")} pressed={!!map} onClick={onMap}>
          <MapIcon />
        </ToolbarButton>
      ) : null}
      <Divider />
      <ToolbarButton label={t("zoomOut")} onClick={() => flow.zoomOut()}>
        <ZoomOutIcon />
      </ToolbarButton>
      <span className="w-10 text-center text-xs tabular-nums">
        {Math.round(zoom * 100)}%
      </span>
      <ToolbarButton label={t("zoomIn")} onClick={() => flow.zoomIn()}>
        <ZoomInIcon />
      </ToolbarButton>
      <ToolbarButton label={t("fit")} onClick={() => flow.fitView(FIT)}>
        <MaximizeIcon />
      </ToolbarButton>
      {end ? (
        <>
          <Divider />
          {end}
        </>
      ) : null}
    </Panel>
  )
}
