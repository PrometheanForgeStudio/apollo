"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  ChevronDownIcon,
  ChevronRightIcon,
  PlayIcon,
  SquarePenIcon,
  WorkflowIcon,
} from "lucide-react"
import { type Node, type NodeProps, useUpdateNodeInternals } from "@xyflow/react"

import {
  NodeFrame,
  NodePorts,
  PortHandle,
  type PortSpec,
} from "@workspace/flow/node-frame"
import { RerouteCard } from "@workspace/flow/reroute-card"
import { Button } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

import { EditorContext } from "@workspace/flow-editor/editor-context"
import {
  extensionNode,
  ExtensionsContext,
} from "@workspace/flow-editor/extensions"
import type { NodeIcons, RunState } from "@workspace/flow-editor/host"
import { colour, tintOf } from "@workspace/flow-editor/kinds"
import { outputType, setMode } from "@workspace/flow-editor/model/edit"
import type { GraphNode, NodeKind } from "@workspace/flow-editor/model/workflow"
import { NodeActions } from "@workspace/flow-editor/node-actions"
import { NodeOptions } from "@workspace/flow-editor/node-options"
import { NodeSettings, withParam } from "@workspace/flow-editor/node-settings"
import { NodeTitle } from "@workspace/flow-editor/node-title"
import { NoteNode } from "@workspace/flow-editor/note-node"

export type EditorNode = Node<
  {
    node: GraphNode
    kind?: NodeKind
    inputs: Record<string, string>
    run?: RunState
  },
  "node"
>

/** What the canvas gives its nodes from around the graph. */
export const CanvasContext = React.createContext<{
  icons: NodeIcons
  /** Run a node and what feeds it. Absent while the workflow cannot run. */
  onRunTo?: (node: string) => void
  /** What the last run of a node made, drawn on its card. */
  renderRun?: (run: RunState, selected: boolean) => React.ReactNode
}>({ icons: {} })

const ports = (types: Record<string, string>): PortSpec[] =>
  Object.entries(types).map(([name, type]) => ({ name, colour: colour(type) }))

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
  const { t } = useTranslation("flowEditor")
  const { icons, onRunTo, renderRun } = React.useContext(CanvasContext)
  const editor = React.useContext(EditorContext)
  const measure = useUpdateNodeInternals()
  const bodies = React.useContext(ExtensionsContext).bodies.filter(
    (b) => b.type === node.type
  )
  const [folded, setFolded] = React.useState<boolean>()
  const params = Object.keys(kind?.params ?? {})
  const shown = !!editor && params.length > 0 && !(folded ?? !editor.settings)
  const wanted = Object.keys(inputs).join()
  React.useEffect(
    () => measure(id),
    [measure, id, wanted, shown, selected, node.params, bodies.length]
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
  const Icon = icons[node.type.split(".")[0]!] ?? WorkflowIcon
  if (kind?.editor === "note")
    return <NoteNode node={node} selected={!!selected} />
  if (kind?.editor === "reroute")
    return <RerouteCard tint={rerouted(editor, id)} selected={!!selected} />
  return (
    <NodeFrame
      tint={tint}
      icon={<Icon />}
      title={
        <NodeTitle
          node={node}
          fallback={kind?.title ?? node.type}
          selected={!!selected}
        />
      }
      subtitle={node.type}
      selected={selected}
      className={cn(
        run?.status === "running" && "border-primary",
        (run?.status === "awaiting-approval" || !!run?.state?.waiting) &&
          "border-amber-500",
        (run?.status === "failed" || run?.status === "rejected") &&
          "border-destructive",
        node.mode === "mute" && "opacity-50",
        node.mode === "bypass" && "border-dashed border-violet-500 opacity-70"
      )}
      actions={
        <>
        {params.length ? (
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("nodeSettings")}
            title={t("nodeSettings")}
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
            aria-label={t("openSubgraph")}
            title={t("openSubgraph")}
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
            aria-label={t("runTo")}
            title={t("runTo")}
            onClick={(e) => {
              e.stopPropagation()
              onRunTo(id)
            }}
          >
            <PlayIcon />
          </Button>
        ) : null}
        <NodeActions node={node} kind={kind} />
        </>
      }
    >
      {node.mode && editor ? (
        <div
          role="status"
          className="flex items-center gap-2 border-b bg-amber-500/15 px-3 py-1.5 text-xs font-medium"
        >
          <span className="flex-1">{t(`modes.${node.mode}`)}</span>
          <Button
            variant="outline"
            size="xs"
            className="nodrag nopan"
            onClick={(e) => {
              e.stopPropagation()
              editor.commit((g) => setMode(g, [id], undefined))
            }}
          >
            {t("turnOn")}
          </Button>
        </div>
      ) : null}
      {node.each ? (
        <div className="border-b bg-sky-500/10 px-3 py-1.5 text-xs">
          {t("eachItem", { port: node.each })}
        </div>
      ) : null}
      <NodePorts inputs={ports(listed)} outputs={ports(outputs)} />
      {/* Above the settings: a decision that is waited for stays in view. */}
      {run ? renderRun?.(run, !!selected) : null}
      {editor && bodies.length ? (
        <div className="nodrag cursor-default border-t p-3">
          {bodies.map((body) => (
            <React.Fragment key={body.key}>
              {body.render(
                extensionNode(node, (name, value) =>
                  editor.commit((g) => withParam(g, node, name, value))
                )
              )}
            </React.Fragment>
          ))}
        </div>
      ) : null}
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
                  colour={colour(inputs[name])}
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
    </NodeFrame>
  )
}
