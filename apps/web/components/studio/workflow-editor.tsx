"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  LayoutGridIcon,
  PlusIcon,
  Redo2Icon,
  Trash2Icon,
  Undo2Icon,
} from "lucide-react"
import {
  Background,
  Controls,
  type Connection,
  type Edge,
  Handle,
  type Node,
  type NodeChangeset,
  type NodeProps,
  Position,
  ReactFlow,
  useUpdateNodeInternals,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"

import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"
import { cn } from "@workspace/ui/lib/utils"

import { Choice, Muted } from "@/components/studio/common"
import {
  addNode,
  arrange,
  change,
  connect,
  feeds,
  type Graph,
  type GraphNode,
  inputOf,
  inputPorts,
  type NodeKind,
  type NodeKinds,
  type ParamType,
  remove,
} from "@/lib/studio/workflow"
import { COLOUR, type Kind } from "./pipeline-canvas"

const HISTORY = 100

type History = { past: Graph[]; now: Graph; future: Graph[] }

/** The graph and what it was before. Only the graph: never a run, a file or a decision. */
export function useHistory(initial: Graph) {
  const [history, setHistory] = React.useState<History>({
    past: [],
    now: initial,
    future: [],
  })
  const commit = React.useCallback(
    (next: (graph: Graph) => Graph) =>
      setHistory((h) => {
        const now = next(h.now)
        return JSON.stringify(now) === JSON.stringify(h.now)
          ? h
          : { past: [...h.past, h.now].slice(-HISTORY), now, future: [] }
      }),
    []
  )
  const undo = React.useCallback(
    () =>
      setHistory((h) =>
        h.past.length
          ? {
              past: h.past.slice(0, -1),
              now: h.past.at(-1)!,
              future: [h.now, ...h.future],
            }
          : h
      ),
    []
  )
  const redo = React.useCallback(
    () =>
      setHistory((h) =>
        h.future.length
          ? {
              past: [...h.past, h.now],
              now: h.future[0]!,
              future: h.future.slice(1),
            }
          : h
      ),
    []
  )
  return {
    graph: history.now,
    commit,
    undo,
    redo,
    canUndo: history.past.length > 0,
    canRedo: history.future.length > 0,
  }
}

type EditorNode = Node<
  { node: GraphNode; kind?: NodeKind; inputs: Record<string, string> },
  "node"
>

// Port types that carry a mesh or a picture under a name of their own.
const AS: Record<string, Kind> = {
  json: "data",
  lod: "mesh",
  "web-mesh": "mesh",
  "sheet-prop": "mesh",
  mask: "image",
}

const colour = (kind: string) => {
  const first = kind.split("|")[0]!
  if (/(report|check)$/.test(first)) return COLOUR.report
  return COLOUR[AS[first] ?? (first as Kind)] ?? COLOUR.other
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
          <Handle
            id={name}
            type={side}
            position={left ? Position.Left : Position.Right}
            style={{
              [left ? "left" : "right"]: -13,
              width: 11,
              height: 11,
              border: `2px solid ${colour(kind)}`,
              background: colour(kind),
            }}
          />
          {name}
        </li>
      ))}
    </ul>
  )
}

function EditorCard({
  id,
  data: { node, kind, inputs },
  selected,
}: NodeProps<EditorNode>) {
  // Ports come and go; the connections have to be told where they are.
  const measure = useUpdateNodeInternals()
  const ports = Object.keys(inputs).join()
  React.useEffect(() => measure(id), [measure, id, ports])
  return (
    <div
      className={cn(
        "grid w-56 gap-1 rounded-lg border bg-card p-3 text-card-foreground shadow-sm",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <span className="text-sm font-medium">
        {node.title ?? kind?.title ?? node.type}
      </span>
      <span className="font-mono text-xs text-muted-foreground">
        {node.type}
      </span>
      <div className="flex justify-between gap-2">
        <Ports ports={inputs} side="target" />
        <Ports ports={kind?.outputs ?? {}} side="source" />
      </div>
    </div>
  )
}

const NODE_TYPES = { node: EditorCard }

/** The nodes React Flow draws, keeping what it knows about them: their size and selection. */
function drawn(
  graph: Graph,
  kinds: NodeKinds,
  before: EditorNode[],
  select?: string
): EditorNode[] {
  return graph.nodes.map((node) => {
    const old = before.find((n) => n.id === node.id)
    return {
      ...old,
      id: node.id,
      type: "node",
      position: node.position ?? { x: 0, y: 0 },
      selected: select ? node.id === select : old?.selected,
      data: {
        node,
        kind: kinds[node.type],
        inputs: kinds[node.type]
          ? inputPorts(graph, node, kinds[node.type]!)
          : {},
      },
    }
  })
}

/** A setting that is typed: kept when the field is left, so it is one step to undo. */
function Typed({
  id,
  type,
  value,
  placeholder,
  onCommit,
}: {
  id: string
  /** `lines` keeps line breaks, which a one-line field would drop. */
  type: "text" | "number" | "lines"
  value: string
  placeholder: string
  onCommit: (value: string) => void
}) {
  // Only what was typed is kept: a field may show a value differently from how it was written.
  const edited = React.useRef(false)
  const field = {
    id,
    defaultValue: value,
    placeholder,
    onChange: () => {
      edited.current = true
    },
    onBlur: (e: React.FocusEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      if (edited.current && e.target.value !== value) onCommit(e.target.value)
      edited.current = false
    },
  }
  // Undo changes the value underneath: the key starts the field over from it.
  return type === "lines" ? (
    <Textarea key={value} {...field} />
  ) : (
    <Input
      key={value}
      type={type}
      {...field}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  )
}

function Setting({
  node,
  name,
  param,
  onChange,
}: {
  node: GraphNode
  name: string
  param: ParamType
  onChange: (value: unknown) => void
}) {
  const { t } = useTranslation("studio")
  const value = node.params?.[name]
  const from = inputOf(value)
  const id = `setting-${node.id}-${name}`
  const usual =
    param.default === null || param.default === undefined
      ? ""
      : String(param.default)
  const choices = param.kind === "bool" ? ["true", "false"] : param.choices
  const text =
    value === undefined
      ? ""
      : typeof value === "object"
        ? JSON.stringify(value)
        : String(value)
  // What is not a list yet is kept as typed, so that the check can say so.
  const read = (v: string) => {
    if (v === "") return undefined
    if (param.kind === "number") return Number(v)
    if (param.kind !== "list") return v
    try {
      return JSON.parse(v) as unknown
    } catch {
      return v
    }
  }
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id} className="font-mono text-xs">
        {name}
        {param.required ? " *" : ""}
      </Label>
      {from !== null ? (
        <Muted>{t("workflows.fromInput", { name: from })}</Muted>
      ) : choices.length ? (
        <Choice
          id={id}
          value={value === undefined ? "" : String(value)}
          choices={[
            { value: "", label: t("workflows.usual", { value: usual || "—" }) },
            ...choices.map((c) => ({ value: c, label: c })),
          ]}
          onChange={(v) =>
            onChange(
              v === "" ? undefined : param.kind === "bool" ? v === "true" : v
            )
          }
        />
      ) : (
        <Typed
          id={id}
          type={
            param.kind === "number"
              ? "number"
              : param.lines || param.kind === "list" || text.includes("\n")
                ? "lines"
                : "text"
          }
          value={text}
          placeholder={usual}
          onCommit={(v) => onChange(read(v))}
        />
      )}
    </div>
  )
}

/** Typing keeps its own undo, and a dialog has its own keys. */
const typing = (target: EventTarget | null) =>
  target instanceof Element &&
  !!target.closest("input, textarea, [contenteditable], [role=dialog]")

export function WorkflowEditor({
  history,
  kinds,
}: {
  history: ReturnType<typeof useHistory>
  kinds: NodeKinds
}) {
  const { t } = useTranslation("studio")
  const { graph, commit, undo, redo, canUndo, canRedo } = history
  const [shown, setShown] = React.useState(() => ({
    graph,
    nodes: drawn(graph, kinds, []),
    select: undefined as string | undefined,
  }))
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
  const set = (patch: Partial<GraphNode>) =>
    selected && commit((g) => change(g, selected.id, patch))

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
      <div className="grid min-w-0 content-start gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button size="sm" />}>
              <PlusIcon data-icon="inline-start" /> {t("workflows.addNode")}
            </DropdownMenuTrigger>
            <DropdownMenuContent className="max-h-80 w-auto min-w-56">
              {Object.entries(kinds).map(([type, k]) => (
                <DropdownMenuItem
                  key={type}
                  disabled={
                    !!k.only &&
                    graph.nodes.some((n) => kinds[n.type]?.only === k.only)
                  }
                  onClick={() => {
                    const [next, id] = addNode(graph, type)
                    setShown((s) => ({ ...s, select: id }))
                    commit(() => next)
                  }}
                >
                  <span>{k.title}</span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground">
                    {type}
                  </span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
          <Button
            size="sm"
            variant="outline"
            onClick={undo}
            disabled={!canUndo}
          >
            <Undo2Icon data-icon="inline-start" /> {t("workflows.undo")}
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={redo}
            disabled={!canRedo}
          >
            <Redo2Icon data-icon="inline-start" /> {t("workflows.redo")}
          </Button>
          <Button size="sm" variant="outline" onClick={() => commit(arrange)}>
            <LayoutGridIcon data-icon="inline-start" /> {t("workflows.arrange")}
          </Button>
        </div>
        <div
          role="group"
          aria-label={t("workflows.canvas")}
          className="h-[65vh] overflow-hidden rounded-lg border"
        >
          <ReactFlow
            nodes={shown.nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            onNodesChange={(changes: NodeChangeset<EditorNode>) =>
              setShown((s) => ({ ...s, nodes: changes.applyTo(s.nodes) }))
            }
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
            fitViewOptions={{ maxZoom: 1 }}
            minZoom={0.2}
          >
            <Background />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
      </div>
      <Card className="h-fit">
        <CardContent className="grid gap-3">
          {!selected ? (
            <Muted>{t("workflows.pick")}</Muted>
          ) : (
            <>
              <div className="grid gap-1.5">
                <Label htmlFor="node-title">{t("workflows.title")}</Label>
                <Typed
                  key={selected.id}
                  id="node-title"
                  type="text"
                  value={selected.title ?? ""}
                  placeholder={kind?.title ?? selected.type}
                  onCommit={(v) => set({ title: v || undefined })}
                />
              </div>
              {Object.entries(kind?.params ?? {}).map(([name, param]) => (
                <Setting
                  key={`${selected.id}-${name}`}
                  node={selected}
                  name={name}
                  param={param}
                  onChange={(value) => {
                    const params = { ...selected.params, [name]: value }
                    if (value === undefined) delete params[name]
                    set({ params })
                  }}
                />
              ))}
              <div className="grid gap-1.5">
                <Label htmlFor="node-approval">{t("workflows.approval")}</Label>
                <Choice
                  id="node-approval"
                  // Left unsaid, a node has the first of its gates: a script's always waits.
                  value={selected.approval ?? kind?.approvals[0] ?? "none"}
                  choices={(kind?.approvals ?? ["none"]).map((a) => ({
                    value: a,
                    label: t(`workflows.approvals.${a}`),
                  }))}
                  onChange={(v) =>
                    set({
                      approval:
                        v === kind?.approvals[0]
                          ? undefined
                          : (v as GraphNode["approval"]),
                    })
                  }
                />
              </div>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => commit((g) => remove(g, [selected.id], []))}
              >
                <Trash2Icon data-icon="inline-start" />{" "}
                {t("workflows.deleteNode")}
              </Button>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
