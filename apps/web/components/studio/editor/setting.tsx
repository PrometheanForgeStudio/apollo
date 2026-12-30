"use client"

import { useTranslation } from "react-i18next"
import { DicesIcon } from "lucide-react"
import "@xyflow/react/dist/style.css"
import { Button } from "@workspace/ui/components/button"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import { Choice, Muted } from "@/components/studio/common"
import {
  type Graph,
  type GraphNode,
  inputOf,
  type NodeKinds,
  type ParamType,
} from "@/lib/studio/workflow"
import { sharable } from "@/lib/studio/workflow-edit"
import { Typed } from "./typed"

export function Setting({
  id,
  graph,
  kinds,
  node,
  name,
  param,
  onChange,
  onAsk,
  onShare,
  expanded,
  handle,
}: {
  id: string
  graph: Graph
  kinds: NodeKinds
  /** Ask for it at every run, or stop asking. */
  onAsk: (asked: boolean) => void
  node: GraphNode
  name: string
  param: ParamType
  onChange: (value: unknown) => void
  /** Take the value of an input another setting already asks for. */
  onShare: (input: string) => void
  expanded: boolean
  handle?: React.ReactNode
}) {
  const { t } = useTranslation("studio")
  const written = node.params?.[name]
  const wire = graph.edges.find(
    (e) => e.target === node.id && e.targetPort === name
  )
  const from = inputOf(written)
  // Of a setting asked for at a run, what is set here is what the run gets when it says nothing.
  const value = from === null ? written : graph.inputs?.[from]?.default
  const others =
    from === null && param.kind !== "list"
      ? sharable(graph, kinds, param.kind)
      : []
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
  const label = (
    <Label htmlFor={id} className="font-mono text-xs">
      {name}
      {param.required ? " *" : ""}
    </Label>
  )
  const connected = wire && (
    <Muted>
      {t("workflows.fromNode", { name: `${wire.source}:${wire.sourcePort}` })}
    </Muted>
  )
  // A connection gives it its value: there is nothing to type. A prompt is the exception: what
  // is typed goes around what comes in.
  if (wire && !(name in (kinds[node.type]?.inputs ?? {})))
    return (
      <div className="relative grid gap-1.5">
        {handle}
        {label}
        {connected}
      </div>
    )
  return (
    <div className="relative grid min-w-0 gap-1.5">
      {handle}
      {label}
      {connected}
      {from !== null ? (
        <Muted>{t("workflows.fromInput", { name: from })}</Muted>
      ) : null}
      {choices.length ? (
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
      {name === "seed" ? (
        <Button
          variant="outline"
          size="sm"
          className="justify-self-start"
          onClick={() => onChange(Math.floor(Math.random() * 2 ** 31))}
        >
          <DicesIcon data-icon="inline-start" />
          {t("workflows.randomSeed")}
        </Button>
      ) : null}
      {expanded && others.length ? (
        <Choice
          id={`${id}-shared`}
          value=""
          choices={[
            { value: "", label: t("workflows.sharedNone") },
            ...others.map((input) => ({
              value: input,
              label: t("workflows.sharedInput", { name: input }),
            })),
          ]}
          onChange={(input) => input && onShare(input)}
        />
      ) : null}
      {param.kind !== "list" && (expanded || from !== null) ? (
        <Label className="text-xs font-normal text-muted-foreground">
          <Switch
            size="sm"
            checked={from !== null}
            onCheckedChange={onAsk}
            aria-label={t("workflows.askName", { name })}
          />
          {t("workflows.ask")}
        </Label>
      ) : null}
    </div>
  )
}
