"use client"

import { useTranslation } from "react-i18next"
import "@xyflow/react/dist/style.css"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import { Choice, Muted } from "@/components/studio/common"
import {
  type Graph,
  type GraphNode,
  inputOf,
  type ParamType,
} from "@/lib/studio/workflow"
import { Typed } from "./typed"

export function Setting({
  graph,
  node,
  name,
  param,
  onChange,
  onAsk,
}: {
  graph: Graph
  /** Ask for it at every run, or stop asking. */
  onAsk: (asked: boolean) => void
  node: GraphNode
  name: string
  param: ParamType
  onChange: (value: unknown) => void
}) {
  const { t } = useTranslation("studio")
  const written = node.params?.[name]
  const from = inputOf(written)
  // Of a setting asked for at a run, what is set here is what the run gets when it says nothing.
  const value = from === null ? written : graph.inputs?.[from]?.default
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
      {param.kind !== "list" ? (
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
