"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  Background,
  type Connection,
  type Edge,
  type NodeChangeset,
  ReactFlow,
  SelectionMode,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import {
  addNode,
  arrange,
  change,
  connect,
  feeds,
  inputPorts,
  type NodeKinds,
  remove,
} from "@/lib/studio/workflow"
import {
  colour,
  EditorCard,
  type EditorNode,
} from "@/components/studio/workflow-node"
import {
  FIT,
  type Tool,
  WorkflowToolbar,
} from "@/components/studio/workflow-toolbar"
import { drawn } from "@/components/studio/editor/drawn"
import { NodeInspector } from "@/components/studio/editor/node-inspector"
import type { useHistory } from "@/components/studio/editor/use-history"

const NODE_TYPES = { node: EditorCard }

/** Typing keeps its own undo, and a dialog has its own keys. */
const typing = (target: EventTarget | null) =>
  target instanceof Element &&
  !!target.closest("input, textarea, [contenteditable], [role=dialog]")

export function WorkflowEditor({
  history,
  kinds,
  runs,
  onRun,
}: {
  history: ReturnType<typeof useHistory>
  kinds: NodeKinds
  /** What the run being shown made, by node. */
  runs: Record<string, EditorNode["data"]["run"]>
  onRun?: () => void
}) {
  const { t } = useTranslation("studio")
  const { graph, commit, undo, redo, canUndo, canRedo } = history
  const [shown, setShown] = React.useState(() => ({
    graph,
    nodes: drawn(graph, kinds, []),
    select: undefined as string | undefined,
  }))
  const [tool, setTool] = React.useState<Tool>("pan")
  // Draw again as soon as the graph changes, by an edit or by undo.
  if (shown.graph !== graph)
    setShown({
      graph,
      nodes: drawn(graph, kinds, shown.nodes, shown.select),
      select: undefined,
    })

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const key = e.key.toLowerCase()
      if (!(e.metaKey || e.ctrlKey) || typing(e.target)) return
      if (key === "z") (e.shiftKey ? redo : undo)()
      else if (key === "y") redo()
      else return
      e.preventDefault()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [undo, redo])

  const portKind = (id: string, port: string, side: "inputs" | "outputs") => {
    const node = graph.nodes.find((n) => n.id === id)
    const kind = node && kinds[node.type]
    if (!kind) return undefined
    return side === "outputs"
      ? kind.outputs[port]
      : inputPorts(graph, node, kind)[port]
  }
  const edges: Edge[] = graph.edges.map((e) => ({
    id: `${e.target}:${e.targetPort}`,
    source: e.source,
    sourceHandle: e.sourcePort,
    target: e.target,
    targetHandle: e.targetPort,
    style: {
      stroke: colour(portKind(e.source, e.sourcePort, "outputs") ?? "other"),
      strokeWidth: 2,
    },
  }))
  const fits = (c: Connection | Edge) => {
    const made = portKind(c.source, c.sourceHandle ?? "", "outputs")
    return (
      !!made &&
      !!portKind(c.target, c.targetHandle ?? "", "inputs")
        ?.split("|")
        .includes(made) &&
      !feeds(graph, c.target, c.source)
    )
  }
  const selected = graph.nodes.find((n) =>
    shown.nodes.some((d) => d.id === n.id && d.selected)
  )
  const kind = selected ? kinds[selected.type] : undefined

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
      <div className="grid min-w-0 content-start gap-2">
        <div
          role="group"
          aria-label={t("workflows.canvas")}
          className="h-[72vh] min-h-96 overflow-hidden rounded-lg border"
        >
          <ReactFlow
            nodes={shown.nodes.map((n) => ({
              ...n,
              data: { ...n.data, run: runs[n.id] },
            }))}
            edges={edges}
            nodeTypes={NODE_TYPES}
            onNodesChange={(changes: NodeChangeset<EditorNode>) =>
              setShown((s) => ({ ...s, nodes: changes.applyTo(s.nodes) }))
            }
            panOnDrag={tool === "pan"}
            selectionOnDrag={tool === "select"}
            selectionMode={SelectionMode.Partial}
            onNodeDragStop={(_, __, moved) =>
              commit((g) =>
                moved.reduce(
                  (next, n) =>
                    change(next, n.id, {
                      position: {
                        x: Math.round(n.position.x),
                        y: Math.round(n.position.y),
                      },
                    }),
                  g
                )
              )
            }
            isValidConnection={fits}
            onConnect={(c) =>
              commit((g) =>
                connect(g, {
                  source: c.source,
                  sourcePort: c.sourceHandle!,
                  target: c.target,
                  targetPort: c.targetHandle!,
                })
              )
            }
            // One step to undo, however much was selected.
            onDelete={({ nodes, edges: cut }) =>
              commit((g) =>
                remove(
                  g,
                  nodes.map((n) => n.id),
                  cut.map((e) => ({
                    target: e.target,
                    targetPort: e.targetHandle!,
                  }))
                )
              )
            }
            deleteKeyCode={["Backspace", "Delete"]}
            fitView
            fitViewOptions={FIT}
            minZoom={0.2}
          >
            <Background />
            <WorkflowToolbar
              graph={graph}
              kinds={kinds}
              tool={tool}
              onTool={setTool}
              onAdd={(type) => {
                const [next, id] = addNode(graph, type)
                setShown((s) => ({ ...s, select: id }))
                commit(() => next)
              }}
              onUndo={canUndo ? undo : undefined}
              onRedo={canRedo ? redo : undefined}
              onArrange={() => commit(arrange)}
              onRun={onRun}
            />
          </ReactFlow>
        </div>
      </div>
      <NodeInspector
        graph={graph}
        selected={selected}
        kind={kind}
        commit={commit}
      />
    </div>
  )
}
