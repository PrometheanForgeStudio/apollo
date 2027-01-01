"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  type Connection,
  type Edge,
  type NodeChangeset,
  type OnConnectEnd,
  type ReactFlowInstance,
} from "@xyflow/react"

import { FlowCanvas, type Tool } from "@workspace/flow/canvas"
import { ChoiceEdge } from "@workspace/flow/choice-edge"
import { droppedWire, useAddMenu, useReconnect } from "@workspace/flow/connect"
import { NodePicker } from "@workspace/flow/node-picker"
import { NodeWheel } from "@workspace/flow/node-wheel"
import { useFileDrop } from "@workspace/flow/use-file-drop"
import { useKeys } from "@workspace/flow/use-keys"

import { type CanvasNode, drawn } from "@workspace/flow-editor/drawn"
import { EditorContext } from "@workspace/flow-editor/editor-context"
import { GROUP, GroupCard } from "@workspace/flow-editor/group-node"
import {
  ExtensionsContext,
  NO_EXTENSIONS,
} from "@workspace/flow-editor/extensions"
import type { EditorHost, RunState } from "@workspace/flow-editor/host"
import { colour, tintOf } from "@workspace/flow-editor/kinds"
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
} from "@workspace/flow-editor/model/edit"
import { collapse, reaches } from "@workspace/flow-editor/model/subgraphs"
import {
  addNode,
  allNodes,
  arrange,
  change,
  feeds,
  type Graph,
  type NodeKinds,
  remove,
  SCHEMA,
} from "@workspace/flow-editor/model/workflow"
import { CanvasContext, EditorCard } from "@workspace/flow-editor/node"
import { ScopeBar } from "@workspace/flow-editor/scope-bar"
import { EditorToolbar } from "@workspace/flow-editor/toolbar"
import { useEditorEvents } from "@workspace/flow-editor/use-editor-events"
import type { useGraphHistory } from "@workspace/flow-editor/use-graph-history"
import { useScope } from "@workspace/flow-editor/use-scope"

const NODE_TYPES = { node: EditorCard, frame: GroupCard }
const EDGE_TYPES = { item: ChoiceEdge }

// A list's length is only known when it has been made.
const NUMBERS = Array.from({ length: 16 }, (_, i) => i + 1)

export function WorkflowEditor<R extends RunState>({
  history,
  kinds: types,
  host,
  runs,
  renderRun,
  onRunTo,
  onRun,
}: {
  history: ReturnType<typeof useGraphHistory>
  kinds: NodeKinds
  host: EditorHost
  /** What the run being shown made, by node. */
  runs: Record<string, R>
  /** Draws that on a node's card. */
  renderRun?: (run: R, selected: boolean) => React.ReactNode
  /** Run a node and what feeds it. Absent while the workflow cannot run. */
  onRunTo?: (node: string) => void
  onRun?: () => void
}) {
  const { t } = useTranslation("flowEditor")
  const { undo, redo, canUndo, canRedo } = history
  const scope = useScope(history, types)
  const { graph, kinds, commit } = scope
  const extensions = host.extensions ?? NO_EXTENSIONS
  useEditorEvents(scope.whole, runs, extensions.events)
  const [shown, setShown] = React.useState(() => ({
    graph,
    nodes: drawn(graph, kinds, []),
    select: undefined as string | undefined,
  }))
  const [tool, setTool] = React.useState<Tool>("pan")
  const [settings, setSettings] = React.useState(true)
  const [map, setMap] = React.useState(true)
  const [snap, setSnap] = React.useState(false)
  const flow = React.useRef<ReactFlowInstance<CanvasNode> | null>(null)
  // A node being added on the canvas.
  const menu = useAddMenu(flow)
  const { adding } = menu

  /** A workflow dropped in is opened here; other files become the node that reads them. */
  async function dropped(files: File[], at: { x: number; y: number }) {
    const main = host.files.main(files)
    if (/\.json$/i.test(main.name)) {
      const data = JSON.parse(await main.text()) as Graph
      if (data.schema !== SCHEMA || !Array.isArray(data.nodes))
        throw new Error(t("notWorkflow"))
      // It stays this workflow: only what is in it changes, and undo brings the old back.
      const next = data.nodes.every((n) => n.position) ? data : arrange(data)
      return commit((g) => ({ ...next, id: g.id }))
    }
    const read = await host.files.read(files, main)
    if (!read) throw new Error(t("cannotDrop", { name: main.name }))
    commit((g) => {
      const [next, id] = addNode(g, read.type)
      return change(next, id, {
        params: read.params,
        position: { x: Math.round(at.x), y: Math.round(at.y) },
      })
    })
    host.done(t("added", { name: main.name }))
  }
  const drop = useFileDrop(flow, (files, at) => {
    dropped(files, at).catch(host.failed)
  })
  const picked = shown.nodes.filter((n) => n.selected)
  const pickedNodes = picked.filter((n) => n.type === "node").map((n) => n.id)
  // Draw again as soon as the graph changes, by an edit or by undo.
  if (shown.graph !== graph)
    setShown({
      graph,
      nodes: drawn(graph, kinds, shown.nodes, shown.select),
      select: undefined,
    })

  const ids = () => picked.map((n) => n.id)
  useKeys({
    z: undo,
    "shift+z": redo,
    y: redo,
    m: () => commit((g) => toggleMode(g, kinds, ids(), "mute")),
    b: () => commit((g) => toggleMode(g, kinds, ids(), "bypass")),
    g: () => group(),
  })

  /** A box around what is selected, or an empty one in the middle of the view. */
  function group() {
    const nodes = picked.filter((n) => n.type === "node")
    const view = flow.current
    if (!view) return
    const around = nodes.length
      ? view.getNodesBounds(nodes)
      : { ...view.screenToFlowPosition(middle()), width: 280, height: 160 }
    commit((g) => addGroup(g, around, t("group")))
  }
  /** The selected nodes become a subgraph, used in their place. */
  function pack() {
    // Left unselected: React Flow's box around a selection would lie over the new node's buttons.
    const [next] = collapse(
      graph,
      kinds,
      pickedNodes,
      t("subgraph"),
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
    if (item === undefined) return {}
    const numbers =
      item === "all" || NUMBERS.includes(item) ? NUMBERS : [...NUMBERS, item]
    return {
      type: "item",
      data: {
        value: String(item),
        label: t("itemsOfList"),
        options: [
          { value: "all", label: t("allItems") },
          ...numbers.map((n) => ({
            value: String(n),
            label: t("itemNumber", { number: n }),
          })),
        ],
        onPick: (next: string) =>
          commit((g) =>
            useItem(
              g,
              edge.target,
              edge.targetPort,
              next === "all" ? "all" : Number(next)
            )
          ),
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

  // Dragged off its input: moved to another, or removed when let go on nothing.
  const unwired = (g: Graph, old: Edge) =>
    remove(g, [], [{ target: old.target, targetPort: old.targetHandle! }])
  const reconnect = useReconnect({
    onMove: (old, c) => commit((g) => join(unwired(g, old), kinds, wired(c))),
    onRemove: (old) => commit((g) => tidyLists(unwired(g, old))),
  })

  const connectEnd: OnConnectEnd = (event, state) => {
    if (reconnect.moving()) return
    const found = droppedWire(event, state, (node, port, from) =>
      (from === "source" ? outputType : inputType)(graph, kinds, node, port)
    )
    if (found) menu.open(found.point, found.wire)
  }

  /** Add the node where it was asked for, and join it to the wire that asked. */
  function addAt(type: string, { at, wire }: NonNullable<typeof adding>) {
    menu.close()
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

  /** A workflow has only one of some nodes. */
  const there = (type: string) =>
    !!kinds[type]!.only &&
    allNodes(graph).some((n) => kinds[n.type]?.only === kinds[type]!.only)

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
        aria-label={t("canvas")}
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
          <ExtensionsContext.Provider value={extensions}>
            {/* Runs are of the workflow: inside a subgraph there is nothing to run up to. */}
            <CanvasContext.Provider
              value={{
                icons: host.icons,
                onRunTo: scope.name ? undefined : onRunTo,
                renderRun: renderRun as
                  | ((run: RunState, selected: boolean) => React.ReactNode)
                  | undefined,
              }}
            >
              <FlowCanvas<CanvasNode>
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
                tool={tool}
                snap={snap}
                map={map}
                mapColor={(n) =>
                  n.type === "node"
                    ? tintOf(n.data.kind?.outputs ?? {}, n.data.inputs)
                    : "transparent"
                }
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
                  menu.open(e)
                }}
                {...reconnect.handlers}
                // One step to undo, however much was selected.
                onDelete={({ nodes, edges: cut }) =>
                  commit((g) =>
                    tidyLists(
                      removeGroups(
                        remove(
                          g,
                          nodes
                            .filter((n) => n.type === "node")
                            .map((n) => n.id),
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
              >
                <EditorToolbar
                  start={
                    <NodePicker
                      nodes={addable}
                      disabled={there}
                      shortcuts={host.shortcuts}
                      onPick={(type) => {
                        const [next, id] = addNode(graph, type, scope.taken())
                        setShown((s) => ({ ...s, select: id }))
                        commit(() => next)
                      }}
                    />
                  }
                  tool={tool}
                  onTool={setTool}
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
                  added={extensions.toolbar.map(({ run, ...button }) => ({
                    ...button,
                    onClick: () => run(scope.whole),
                  }))}
                />
              </FlowCanvas>
            </CanvasContext.Provider>
          </ExtensionsContext.Provider>
        </EditorContext.Provider>
      </div>
      {adding && !adding.search ? (
        <NodeWheel
          at={adding.screen}
          nodes={fitting}
          families={host.families(Object.keys(fitting))}
          disabled={there}
          shortcuts={host.shortcuts}
          onPick={(type) => addAt(type, adding)}
          onSearch={menu.search}
          onClose={menu.close}
        />
      ) : null}
      {adding?.search ? (
        <NodePicker
          nodes={fitting}
          disabled={there}
          shortcuts={host.shortcuts}
          onPick={(type) => addAt(type, adding)}
          onClose={menu.close}
        />
      ) : null}
    </div>
  )
}
