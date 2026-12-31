"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  Background,
  type Connection,
  type Edge,
  MiniMap,
  type NodeChangeset,
  type OnConnectEnd,
  ReactFlow,
  type ReactFlowInstance,
  SelectionMode,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import {
  addNode,
  arrange,
  change,
  feeds,
  type Graph,
  type NodeKinds,
  remove,
} from "@/lib/studio/workflow"
import {
  addGroup,
  fits as typesFit,
  inputType,
  join,
  moveGroup,
  outputType,
  portFor,
  removeGroups,
  takesItems,
  tidyLists,
  toggleMode,
  useItem,
} from "@/lib/studio/workflow-edit"
import { collapse, reaches } from "@/lib/studio/subgraphs"
import {
  CanvasContext,
  colour,
  EditorCard,
  type EditorNode,
  tintOf,
} from "@/components/studio/workflow-node"
import {
  FIT,
  type Tool,
  WorkflowToolbar,
} from "@/components/studio/workflow-toolbar"
import { type CanvasNode, drawn } from "@/components/studio/editor/drawn"
import { EditorContext } from "@/components/studio/editor/editor-context"
import { GROUP, GroupBox } from "@/components/studio/editor/group-box"
import { useFileDrop } from "@/components/studio/editor/use-file-drop"
import { ScopeBar } from "@/components/studio/editor/scope-bar"
import { useScope } from "@/components/studio/editor/use-scope"
import { NodePicker } from "@/components/studio/node-picker"
import { NodeWheel } from "@/components/studio/editor/node-wheel"
import { ItemEdge } from "@/components/studio/editor/item-edge"
import type { useHistory } from "@/components/studio/editor/use-history"

const NODE_TYPES = { node: EditorCard, frame: GroupBox }
const EDGE_TYPES = { item: ItemEdge }

/** Typing keeps its own undo, and a dialog has its own keys. */
const typing = (target: EventTarget | null) =>
  target instanceof Element &&
  !!target.closest("input, textarea, [contenteditable], [role=dialog]")

export function WorkflowEditor({
  history,
  kinds: types,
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
  const { undo, redo, canUndo, canRedo } = history
  const scope = useScope(history, types)
  const { graph, kinds, commit } = scope
  const outer = React.useContext(CanvasContext)
  const [shown, setShown] = React.useState(() => ({
    graph,
    nodes: drawn(graph, kinds, []),
    select: undefined as string | undefined,
  }))
  const [tool, setTool] = React.useState<Tool>("pan")
  const [settings, setSettings] = React.useState(true)
  const [map, setMap] = React.useState(true)
  const [snap, setSnap] = React.useState(false)
  /** A node being added on the canvas: by right-click, or by a wire let go on nothing. */
  const [adding, setAdding] = React.useState<{
    /** On the screen, for the wheel, and on the graph, for the node. */
    screen: { x: number; y: number }
    at: { x: number; y: number }
    wire?: {
      node: string
      port: string
      from: "source" | "target"
      type: string
    }
    /** Looking by name instead of on the wheel. */
    search?: boolean
  }>()
  const reconnecting = React.useRef(false)
  const flow = React.useRef<ReactFlowInstance<CanvasNode> | null>(null)
  const drop = useFileDrop(graph, commit, flow)
  const picked = shown.nodes.filter((n) => n.selected)
  const pickedNodes = picked.filter((n) => n.type === "node").map((n) => n.id)
  // Draw again as soon as the graph changes, by an edit or by undo.
  if (shown.graph !== graph)
    setShown({
      graph,
      nodes: drawn(graph, kinds, shown.nodes, shown.select),
      select: undefined,
    })

  const onKey = React.useEffectEvent((e: KeyboardEvent) => {
    const key = e.key.toLowerCase()
    if (!(e.metaKey || e.ctrlKey) || typing(e.target)) return
    const ids = picked.map((n) => n.id)
    if (key === "z") (e.shiftKey ? redo : undo)()
    else if (key === "y") redo()
    else if (key === "m") commit((g) => toggleMode(g, kinds, ids, "mute"))
    else if (key === "b") commit((g) => toggleMode(g, kinds, ids, "bypass"))
    else if (key === "g") group()
    else return
    e.preventDefault()
  })
  React.useEffect(() => {
    const listen = (e: KeyboardEvent) => onKey(e)
    window.addEventListener("keydown", listen)
    return () => window.removeEventListener("keydown", listen)
  }, [])

  /** A box around what is selected, or an empty one in the middle of the view. */
  function group() {
    const nodes = picked.filter((n) => n.type === "node")
    const view = flow.current
    if (!view) return
    const around = nodes.length
      ? view.getNodesBounds(nodes)
      : { ...view.screenToFlowPosition(middle()), width: 280, height: 160 }
    commit((g) => addGroup(g, around, t("workflows.group")))
  }
  /** The selected nodes become a subgraph, used in their place. */
  function pack() {
    // Left unselected: React Flow's box around a selection would lie over the new node's buttons.
    const [next] = collapse(
      graph,
      kinds,
      pickedNodes,
      t("workflows.subgraph"),
      scope.taken()
    )
    commit(() => next)
  }
  /** What can be added here: not a subgraph that would then hold itself. */
  const addable = Object.fromEntries(
    Object.entries(kinds).filter(
      ([, kind]) =>
        !scope.name ||
        !kind.subgraph ||
        !reaches(graph, kind.subgraph).has(scope.name)
    )
  )
  const canvas = React.useRef<HTMLDivElement>(null)
  const middle = () => {
    const box = canvas.current!.getBoundingClientRect()
    return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
  }

  /** A wire that carries a list into an input for one thing says which of them go on. */
  function chosen(edge: Graph["edges"][number]) {
    const node = graph.nodes.find((n) => n.id === edge.target)
    const item =
      node?.each === edge.targetPort ? "all" : node?.take?.[edge.targetPort]
    return item === undefined
      ? {}
      : {
          type: "item",
          data: {
            item,
            onPick: (next: number | "all") =>
              commit((g) => useItem(g, edge.target, edge.targetPort, next)),
          },
        }
  }

  const edges: Edge[] = graph.edges.map((edge) => ({
    ...chosen(edge),
    id: `${edge.target}:${edge.targetPort}`,
    // An output feeds many, so only the end at the input is picked up and moved.
    reconnectable: "target",
    animated: !scope.name && runs[edge.target]?.status === "running",
    source: edge.source,
    sourceHandle: edge.sourcePort,
    target: edge.target,
    targetHandle: edge.targetPort,
    style: {
      stroke: colour(
        outputType(graph, kinds, edge.source, edge.sourcePort) ?? "other"
      ),
      strokeWidth: 2,
    },
  }))
  const fits = (c: Connection | Edge) => {
    const made = outputType(graph, kinds, c.source, c.sourceHandle ?? "")
    const takes = inputType(graph, kinds, c.target, c.targetHandle ?? "")
    return (
      !!made &&
      !!takes &&
      (typesFit(made, takes) ||
        (made === "list" &&
          takesItems(graph, kinds, c.target, c.targetHandle ?? ""))) &&
      !feeds(graph, c.target, c.source)
    )
  }
  const wired = (c: Connection) => ({
    source: c.source,
    sourcePort: c.sourceHandle!,
    target: c.target,
    targetPort: c.targetHandle!,
  })

  const connectEnd: OnConnectEnd = (event, state) => {
    const { fromNode, fromHandle } = state
    if (reconnecting.current || !fromNode || !fromHandle?.id) return
    const on = event.target as Element
    if (!on.classList.contains("react-flow__pane") || !flow.current) return
    const from = fromHandle.type
    const type = (from === "source" ? outputType : inputType)(
      graph,
      kinds,
      fromNode.id,
      fromHandle.id
    )
    if (!type) return
    const point = "changedTouches" in event ? event.changedTouches[0]! : event
    openWheel(point, {
      node: fromNode.id,
      port: fromHandle.id,
      from,
      type,
    })
  }

  function openWheel(
    point: { clientX: number; clientY: number },
    wire?: NonNullable<typeof adding>["wire"]
  ) {
    if (!flow.current) return
    const screen = { x: point.clientX, y: point.clientY }
    setAdding({
      screen,
      at: flow.current.screenToFlowPosition(screen),
      wire,
    })
  }

  /** Add the node where it was asked for, and join it to the wire that asked. */
  function addAt(type: string, { at, wire }: NonNullable<typeof adding>) {
    setAdding(undefined)
    const [next, id] = addNode(graph, type, scope.taken())
    const placed = change(next, id, {
      position: { x: Math.round(at.x), y: Math.round(at.y) },
    })
    setShown((s) => ({ ...s, select: id }))
    if (!wire) return commit(() => placed)
    const port = portFor(kinds[type]!, wire.from, wire.type)!
    const edge =
      wire.from === "source"
        ? {
            source: wire.node,
            sourcePort: wire.port,
            target: id,
            targetPort: port,
          }
        : {
            source: id,
            sourcePort: port,
            target: wire.node,
            targetPort: wire.port,
          }
    commit(() => join(placed, kinds, edge))
  }

  const fitting = adding?.wire
    ? Object.fromEntries(
        Object.entries(addable).filter(([, kind]) =>
          portFor(kind, adding.wire!.from, adding.wire!.type)
        )
      )
    : addable

  /** Where a drag left things: a group takes what is in it along. */
  function moved(g: Graph, nodes: CanvasNode[]) {
    const boxes = nodes.filter((n) => n.type === "frame")
    const after = boxes.reduce(
      (next, n) => moveGroup(next, n.id.slice(GROUP.length), n.position),
      g
    )
    // What a group carried is not moved twice.
    return nodes
      .filter((n) => n.type === "node")
      .reduce(
        (next, n) =>
          change(next, n.id, {
            position: {
              x: Math.round(n.position.x),
              y: Math.round(n.position.y),
            },
          }),
        after
      )
  }

  return (
    <div className="grid min-w-0 content-start gap-2">
      <ScopeBar
        graph={scope.whole}
        path={scope.path}
        onUp={scope.up}
        commit={history.commit}
      />
      <div
        ref={canvas}
        {...drop}
        role="group"
        aria-label={t("workflows.canvas")}
        className="h-[72vh] min-h-96 overflow-hidden rounded-lg border"
      >
        <EditorContext.Provider
          value={{
            graph,
            kinds,
            commit,
            settings,
            open: scope.open,
            taken: scope.taken,
            inside: scope.name
              ? { name: scope.name, commit: history.commit }
              : undefined,
          }}
        >
          {/* Runs are of the workflow: inside a subgraph there is nothing to run up to. */}
          <CanvasContext.Provider value={scope.name ? {} : outer}>
            <ReactFlow<CanvasNode>
              onInit={(instance) => (flow.current = instance)}
              nodes={shown.nodes.map((n) =>
                n.type === "node" && !scope.name
                  ? { ...n, data: { ...n.data, run: runs[n.id] } }
                  : n
              )}
              edges={edges}
              nodeTypes={NODE_TYPES}
              onNodesChange={(changes: NodeChangeset<CanvasNode>) =>
                setShown((s) => ({ ...s, nodes: changes.applyTo(s.nodes) }))
              }
              panOnDrag={tool === "pan"}
              selectionOnDrag={tool === "select"}
              selectionMode={SelectionMode.Partial}
              onNodeDoubleClick={(_, n) => {
                const name = n.type === "node" && n.data.kind?.subgraph
                if (name) scope.open(name)
              }}
              onNodeDragStop={(_, __, dragged) =>
                commit((g) => moved(g, dragged))
              }
              isValidConnection={fits}
              edgeTypes={EDGE_TYPES}
              onConnect={(c) => commit((g) => join(g, kinds, wired(c)))}
              onConnectEnd={connectEnd}
              onPaneContextMenu={(e) => {
                e.preventDefault()
                openWheel(e)
              }}
              // Dragged off its input: moved to another, or removed when let go on nothing.
              onReconnectStart={() => (reconnecting.current = true)}
              onReconnect={(old, c) => {
                reconnecting.current = false
                commit((g) =>
                  join(
                    remove(
                      g,
                      [],
                      [{ target: old.target, targetPort: old.targetHandle! }]
                    ),
                    kinds,
                    wired(c)
                  )
                )
              }}
              onReconnectEnd={(_, old) => {
                if (reconnecting.current)
                  commit((g) =>
                    tidyLists(
                      remove(
                        g,
                        [],
                        [{ target: old.target, targetPort: old.targetHandle! }]
                      )
                    )
                  )
                reconnecting.current = false
              }}
              // The app's theme, not the system's.
              style={{ colorScheme: "inherit" }}
              snapToGrid={snap}
              snapGrid={[20, 20]}
              // One step to undo, however much was selected.
              onDelete={({ nodes, edges: cut }) =>
                commit((g) =>
                  tidyLists(
                    removeGroups(
                      remove(
                        g,
                        nodes.filter((n) => n.type === "node").map((n) => n.id),
                        cut.map((e) => ({
                          target: e.target,
                          targetPort: e.targetHandle!,
                        }))
                      ),
                      nodes
                        .filter((n) => n.type === "frame")
                        .map((n) => n.id.slice(GROUP.length))
                    )
                  )
                )
              }
              deleteKeyCode={["Backspace", "Delete"]}
              fitView
              fitViewOptions={FIT}
              minZoom={0.2}
            >
              <Background />
              {map ? (
                <MiniMap<CanvasNode>
                  pannable
                  zoomable
                  className="max-lg:hidden"
                  style={{ width: 160, height: 110 }}
                  nodeColor={(n) =>
                    n.type === "node"
                      ? tintOf(n.data.kind?.outputs ?? {}, n.data.inputs)
                      : "transparent"
                  }
                />
              ) : null}
              <WorkflowToolbar
                graph={graph}
                kinds={addable}
                tool={tool}
                onTool={setTool}
                onAdd={(type) => {
                  const [next, id] = addNode(graph, type, scope.taken())
                  setShown((s) => ({ ...s, select: id }))
                  commit(() => next)
                }}
                onUndo={canUndo ? undo : undefined}
                onRedo={canRedo ? redo : undefined}
                onArrange={() => {
                  const heights = new Map(
                    shown.nodes.flatMap((n) =>
                      n.measured?.height ? [[n.id, n.measured.height]] : []
                    )
                  )
                  commit((g) => arrange(g, heights))
                }}
                onGroup={group}
                onSubgraph={pickedNodes.length ? pack : undefined}
                settings={settings}
                onSettings={() => setSettings((s) => !s)}
                map={map}
                onMap={() => setMap((m) => !m)}
                snap={snap}
                onSnap={() => setSnap((s) => !s)}
                onRun={onRun}
              />
            </ReactFlow>
          </CanvasContext.Provider>
        </EditorContext.Provider>
      </div>
      {adding && !adding.search ? (
        <NodeWheel
          at={adding.screen}
          graph={graph}
          kinds={fitting}
          onPick={(type) => addAt(type, adding)}
          onSearch={() => setAdding({ ...adding, search: true })}
          onClose={() => setAdding(undefined)}
        />
      ) : null}
      {adding?.search ? (
        <NodePicker
          graph={graph}
          kinds={fitting}
          onPick={(type) => addAt(type, adding)}
          onClose={() => setAdding(undefined)}
        />
      ) : null}
    </div>
  )
}
