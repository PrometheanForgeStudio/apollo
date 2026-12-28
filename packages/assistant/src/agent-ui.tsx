"use client"

import * as React from "react"

import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { Slider } from "@workspace/ui/components/slider"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import {
  ToggleGroup,
  ToggleGroupItem,
} from "@workspace/ui/components/toggle-group"

import { CodeViewer } from "@workspace/chat/code-viewer"
import { FileTree } from "@workspace/chat/elements/file-tree"
import { Plan, StepLine } from "@workspace/chat/elements/plan"
import { Queue } from "@workspace/chat/elements/queue"
import { SourceLinks } from "@workspace/chat/elements/sources"
import { StackTrace } from "@workspace/chat/elements/stack-trace"
import { Suggestions } from "@workspace/chat/elements/suggestion"
import { Task } from "@workspace/chat/elements/task"
import { Terminal } from "@workspace/chat/elements/terminal"
import { TestResults } from "@workspace/chat/elements/test-results"
import { Markdown } from "@workspace/chat/markdown"
import { args, record, traceback } from "@workspace/assistant/results"
import type { ChartData } from "@workspace/assistant/agent-chart"
import { AgentSandbox } from "@workspace/assistant/agent-sandbox"
import type { PlanStep } from "@workspace/assistant/use-chat"
import type { AssistantExtension } from "@workspace/assistant/extension"

// Draws what an agent asked for with a `show_ui` tool, from a fixed set of
// blocks. The arguments are the model's text: read them as that, and never as HTML in this
// page. The one block that is HTML, `custom`, runs shut off in `agent-sandbox.tsx`.

type Block = Record<string, unknown>

// Loaded when a chart is first drawn: the library is large.
const AgentChart = React.lazy(() => import("@workspace/assistant/agent-chart"))
const MAX_SERIES = 4

const string = (value: unknown) =>
  typeof value === "string" || typeof value === "number" ? String(value) : ""
const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : [])

function Form({
  block,
  disabled,
  onSend,
}: {
  block: Block
  disabled: boolean
  onSend: (message: string) => void
}) {
  const id = React.useId()
  const fields = list(block.fields).map(record)
  const [values, setValues] = React.useState<Record<string, string>>({})
  const value = (field: Block) =>
    values[string(field.name)] ??
    (field.kind === "toggle"
      ? String(field.default === true)
      : string(field.default) ||
        (field.kind === "select" || field.kind === "choice"
          ? string(list(field.options)[0])
          : "") ||
        (field.kind === "slider" ? string(field.min ?? 0) : ""))
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        onSend(fields.map((f) => `${string(f.label)}: ${value(f)}`).join("\n"))
      }}
    >
      {fields.map((field, i) => {
        const name = string(field.name)
        const set = (next: string) => setValues((v) => ({ ...v, [name]: next }))
        const common = { id: `${id}-${i}`, disabled }
        return (
          <div key={i} className="flex flex-col gap-1.5">
            <Label htmlFor={common.id}>{string(field.label)}</Label>
            {field.kind === "choice" || field.kind === "multi" ? (
              <ToggleGroup
                {...common}
                aria-label={string(field.label)}
                variant="outline"
                size="sm"
                className="flex-wrap"
                multiple={field.kind === "multi"}
                // Several picks are kept, and sent, as "a, b".
                value={list(field.options)
                  .map(string)
                  .filter((option) =>
                    field.kind === "multi"
                      ? value(field).split(", ").includes(option)
                      : value(field) === option
                  )}
                onValueChange={(next) => {
                  // One choice stays picked when pressed again.
                  if (field.kind === "multi" || next.length)
                    set(next.join(", "))
                }}
              >
                {list(field.options).map((option, at) => (
                  <ToggleGroupItem
                    key={at}
                    value={string(option)}
                    // The theme's own pressed shade is too faint to read as picked.
                    className="aria-pressed:border-primary aria-pressed:bg-primary aria-pressed:text-primary-foreground"
                  >
                    {string(option)}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            ) : field.kind === "select" ? (
              <NativeSelect
                {...common}
                value={value(field)}
                onChange={(e) => set(e.target.value)}
                className="w-full"
              >
                {list(field.options).map((option, at) => (
                  <NativeSelectOption key={at}>
                    {string(option)}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            ) : field.kind === "toggle" ? (
              <Switch
                {...common}
                checked={value(field) === "true"}
                onCheckedChange={(on) => set(String(on))}
              />
            ) : field.kind === "slider" ? (
              <div className="flex items-center gap-2">
                <Slider
                  {...common}
                  aria-label={string(field.label)}
                  min={Number(field.min ?? 0)}
                  max={Number(field.max ?? 100)}
                  step={
                    (Number(field.max ?? 100) - Number(field.min ?? 0)) / 100
                  }
                  value={[Number(value(field))]}
                  onValueChange={(next) =>
                    set(String(Array.isArray(next) ? next[0] : next))
                  }
                  className="flex-1"
                />
                <span className="text-sm tabular-nums">{value(field)}</span>
              </div>
            ) : (
              <Input
                {...common}
                type={field.kind === "number" ? "number" : "text"}
                value={value(field)}
                onChange={(e) => set(e.target.value)}
              />
            )}
          </div>
        )
      })}
      <Button
        type="submit"
        size="sm"
        className="self-start"
        disabled={disabled}
      >
        {string(block.text) || "Send"}
      </Button>
    </form>
  )
}

const STATUS: Record<string, PlanStep["status"]> = {
  running: "in_progress",
  done: "completed",
  passed: "completed",
  failed: "blocked",
  skipped: "cancelled",
}

const stepsOf = (items: Block[]): PlanStep[] =>
  items.map((item, i) => ({
    id: String(i),
    content: string(item.label),
    status: STATUS[string(item.status)] ?? "pending",
  }))

/** `rows` hold several series, named by `columns` after the first; `items` hold one. */
function chartOf(block: Block): ChartData {
  const number = (value: unknown) => {
    const text = string(value).trim()
    return text && Number.isFinite(Number(text)) ? Number(text) : null
  }
  const rows = list(block.rows).map(list)
  if (rows.length)
    return {
      series: list(block.columns)
        .slice(1, MAX_SERIES + 1)
        .map(string),
      points: rows.map(([label, ...values]) => ({
        label: string(label),
        values: values.slice(0, MAX_SERIES).map(number),
      })),
    }
  return {
    series: [""],
    points: list(block.items)
      .map(record)
      .map((item) => ({
        label: string(item.label),
        values: [number(item.value)],
      })),
  }
}

function Files({ paths }: { paths: string[] }) {
  const [picked, setPicked] = React.useState<string>()
  return <FileTree paths={paths} selected={picked} onSelect={setPicked} />
}

function Body({
  block,
  disabled,
  onSend,
  renderFile,
}: {
  renderFile?: AssistantExtension["renderFile"]
  block: Block
  disabled: boolean
  onSend: (message: string) => void
}) {
  const items = list(block.items).map(record)
  switch (block.type) {
    case "text":
      return <Markdown>{string(block.text)}</Markdown>
    case "stats":
      return (
        <dl className="grid grid-cols-[repeat(auto-fill,minmax(7rem,1fr))] gap-2">
          {items.map((item, i) => (
            <div key={i} className="rounded-lg bg-muted/50 p-2">
              <dt className="text-xs text-muted-foreground">
                {string(item.label)}
              </dt>
              <dd className="text-lg font-medium tabular-nums">
                {string(item.value)}
              </dd>
            </div>
          ))}
        </dl>
      )
    case "bars":
    case "line": {
      const data = chartOf(block)
      return data.points.length ? (
        <React.Suspense fallback={<Skeleton className="h-40 w-full" />}>
          <AgentChart kind={block.type} data={data} />
        </React.Suspense>
      ) : null
    }
    case "custom":
      return (
        <AgentSandbox
          page={string(block.text)}
          title={string(block.title) || string(block.type)}
          height={Math.min(Math.max(Number(block.height) || 360, 120), 800)}
        />
      )
    case "table":
      return (
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                {list(block.columns).map((column, i) => (
                  <TableHead key={i}>{string(column)}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {list(block.rows).map((row, i) => (
                <TableRow key={i}>
                  {list(row).map((cell, at) => (
                    <TableCell key={at}>{string(cell)}</TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )
    case "model":
    case "image":
    case "audio":
    case "video":
    case "gallery":
      return renderFile?.(block) ?? null
    case "code":
      return (
        <CodeViewer
          code={string(block.text)}
          title={string(block.language) || undefined}
          language={string(block.language)}
          lines
        />
      )
    case "plan":
      return (
        <Plan steps={stepsOf(items)} live={false} title={string(block.title)} />
      )
    case "queue":
      return <Queue steps={stepsOf(items)} live={false} />
    case "task":
      return (
        <Task title={string(block.title) || string(block.text)}>
          {stepsOf(items).map((step) => (
            <StepLine key={step.id} step={step} live={false} />
          ))}
        </Task>
      )
    case "file_tree":
      return <Files paths={items.map((i) => string(i.label))} />
    case "terminal":
      return (
        <Terminal
          title={string(block.title) || string(block.type)}
          output={string(block.text)}
        />
      )
    case "test_results":
      return (
        <TestResults
          found={items.map((item) => ({
            label: string(item.label),
            status:
              item.status === "failed"
                ? "fail"
                : // Only what is said to have passed is drawn as passed.
                  item.status === "passed" || item.status === "done"
                  ? "pass"
                  : "skip",
            severity: "error",
            message: string(item.message),
          }))}
        />
      )
    case "stack_trace": {
      const text = string(block.text)
      return (
        <StackTrace
          trace={traceback(text) ?? { error: string(block.title), frames: [] }}
        >
          <CodeViewer code={text} />
        </StackTrace>
      )
    }
    case "sources":
      return (
        <SourceLinks
          sources={items
            .filter((i) => /^https?:\/\//.test(string(i.url)))
            .map((i) => ({
              url: string(i.url),
              title: string(i.label) || null,
            }))}
        />
      )
    case "suggestions":
      return (
        <Suggestions
          items={items.map((item) => ({
            label: string(item.label),
            message: string(item.message) || string(item.label),
          }))}
          disabled={disabled}
          onPick={onSend}
        />
      )
    case "form":
      return <Form block={block} disabled={disabled} onSend={onSend} />
    case "actions":
      return (
        <div className="flex flex-wrap gap-2">
          {items.map((item, i) => {
            const message = string(item.message) || string(item.label)
            return (
              <Button
                key={i}
                size="sm"
                variant="outline"
                // What it sends, which the label may not say.
                title={message}
                disabled={disabled}
                onClick={() => onSend(message)}
              >
                {string(item.label)}
              </Button>
            )
          })}
        </div>
      )
    default:
      return null
  }
}

export const isUiCall = (name: string) => /(^|_)show_ui$/.test(name)

/** Whether it is worth keeping beside the chat: a question alone stays in the thread. */
export const isSurface = (call: string) =>
  list(args(call).blocks).some((b) => record(b).type !== "form")

export const surfaceTitle = (call: string) =>
  list(args(call).blocks)
    .map((b) => string(record(b).title))
    .find(Boolean) ?? ""

/** Blocks in a row that answer to the same key. */
function runs<T>(items: T[], key: (item: T) => unknown) {
  const found: T[][] = []
  for (const item of items) {
    const last = found.at(-1)
    if (last && key(last[0]!) === key(item)) last.push(item)
    else found.push([item])
  }
  return found
}

type Shared = {
  disabled: boolean
  onSend: (message: string) => void
  renderFile?: AssistantExtension["renderFile"]
}

function Section({ block, ...shared }: { block: Block } & Shared) {
  return (
    <section
      className={
        // Only what is filled in is boxed: the rest reads as part of the reply.
        block.type === "form"
          ? "flex min-w-0 flex-col gap-2 rounded-xl border p-3"
          : "flex min-w-0 flex-col gap-2"
      }
    >
      {/* These say their title themselves. */}
      {string(block.title) &&
        !["plan", "task", "terminal"].includes(string(block.type)) && (
          <h3 className="text-sm font-medium">{string(block.title)}</h3>
        )}
      <Body block={block} {...shared} />
    </section>
  )
}

/** Blocks top to bottom, those of half width two to a row where there is room. */
function Rows({ blocks, ...shared }: { blocks: Block[] } & Shared) {
  return (
    <div className="@container flex min-w-0 flex-col gap-4">
      {runs(blocks, (b) => b.half === true).map((run, i) => (
        <div
          key={i}
          className={
            run[0]!.half === true
              ? "grid items-start gap-4 @xl:grid-cols-2"
              : "flex flex-col gap-4"
          }
        >
          {run.map((block, at) => (
            <Section key={at} block={block} {...shared} />
          ))}
        </div>
      ))}
    </div>
  )
}

export function AgentUI({
  call,
  ...shared
}: Shared & {
  /** The call's arguments. `disabled` is set once the conversation has moved past it. */
  call: string
}) {
  const blocks = list(args(call).blocks).slice(0, 20).map(record)
  return (
    <div className="flex w-full min-w-0 flex-col gap-4">
      {runs(blocks, (b) => !!string(b.tab)).map((run, i) => {
        const names = [...new Set(run.map((b) => string(b.tab)))]
        if (!names[0]) return <Rows key={i} blocks={run} {...shared} />
        return (
          <Tabs key={i} defaultValue={names[0]}>
            <TabsList className="max-w-full overflow-x-auto">
              {names.map((name) => (
                <TabsTrigger key={name} value={name}>
                  {name}
                </TabsTrigger>
              ))}
            </TabsList>
            {names.map((name) => (
              // Kept mounted: a form half filled in stays so behind another tab.
              <TabsContent key={name} value={name} keepMounted>
                <Rows
                  blocks={run.filter((b) => string(b.tab) === name)}
                  {...shared}
                />
              </TabsContent>
            ))}
          </Tabs>
        )
      })}
    </div>
  )
}
