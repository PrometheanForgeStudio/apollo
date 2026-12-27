"use client"

import * as React from "react"

import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Slider } from "@workspace/ui/components/slider"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Progress } from "@workspace/ui/components/progress"
import { Switch } from "@workspace/ui/components/switch"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"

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
import type { PlanStep } from "@workspace/assistant/use-chat"
import type { AssistantExtension } from "@workspace/assistant/extension"

// Draws what an agent asked for with a `show_ui` tool, from a fixed set of
// blocks. The arguments are the model's text: read them as that, and never as HTML.

type Block = Record<string, unknown>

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
        (field.kind === "select" ? string(list(field.options)[0]) : "") ||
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
            {field.kind === "select" ? (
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
    case "bars": {
      const most = Math.max(0, ...items.map((i) => Number(i.value) || 0))
      return (
        <ul className="flex flex-col gap-2">
          {items.map((item, i) => (
            <li key={i} className="flex flex-col gap-1 text-sm">
              <span className="flex justify-between gap-2">
                <span>{string(item.label)}</span>
                <span className="tabular-nums">{string(item.value)}</span>
              </span>
              <Progress
                aria-label={string(item.label)}
                value={most ? (100 * (Number(item.value) || 0)) / most : 0}
              />
            </li>
          ))}
        </ul>
      )
    }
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

export function AgentUI({
  call,
  disabled,
  onSend,
  renderFile,
}: {
  renderFile?: AssistantExtension["renderFile"]
  /** The call's arguments. */
  call: string
  /** Set once the conversation has moved past it. */
  disabled: boolean
  onSend: (message: string) => void
}) {
  return (
    <div className="flex w-full min-w-0 flex-col gap-3">
      {list(args(call).blocks)
        .slice(0, 20)
        .map(record)
        .map((block, i) => (
          <section
            key={i}
            className="flex min-w-0 flex-col gap-2 rounded-xl border p-3"
          >
            {/* These say their title themselves. */}
            {string(block.title) &&
              !["plan", "task", "terminal"].includes(string(block.type)) && (
                <h3 className="text-sm font-medium">{string(block.title)}</h3>
              )}
            <Body
              block={block}
              disabled={disabled}
              onSend={onSend}
              renderFile={renderFile}
            />
          </section>
        ))}
    </div>
  )
}
