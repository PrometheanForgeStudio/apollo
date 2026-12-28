"use client"

import type * as React from "react"
import { useTranslation } from "react-i18next"
import { GlobeIcon } from "lucide-react"

import { CodeViewer } from "@workspace/chat/code-viewer"
import { Confirmation } from "@workspace/chat/elements/confirmation"
import { SourceLinks } from "@workspace/chat/elements/sources"
import { StackTrace } from "@workspace/chat/elements/stack-trace"
import type { Status } from "@workspace/chat/elements/status-icon"
import { Subagent } from "@workspace/chat/elements/subagent"
import { Terminal } from "@workspace/chat/elements/terminal"
import { TestResults } from "@workspace/chat/elements/test-results"
import { Tool } from "@workspace/chat/elements/tool"
import {
  args,
  checks,
  command,
  json,
  traceback,
} from "@workspace/assistant/results"
import { ToolPictures } from "@workspace/assistant/parts/tool-pictures"
import type { ChatPart } from "@workspace/assistant/use-chat"

/** A tool the model called, with any pictures it returned under it. */
export function ToolPart(props: React.ComponentProps<typeof ToolCard>) {
  const card = <ToolCard {...props} />
  const { pictures } = props.part
  if (!pictures?.length) return card
  return (
    <div className="flex min-w-0 flex-col gap-2">
      {card}
      <ToolPictures pictures={pictures} />
    </div>
  )
}

/** A tool the model called, drawn for the kind of work it did. */
function ToolCard({
  part,
  waiting,
  live,
  choice,
  onDecide,
}: {
  part: ChatPart
  /** The reply stopped here for an answer. */
  waiting: boolean
  /** The reply it belongs to is still going. */
  live: boolean
  choice?: boolean
  onDecide: (approved: boolean) => void
}) {
  const { t } = useTranslation("assistant")
  if (waiting) {
    const card = (
      <Confirmation
        name={part.name}
        args={part.args}
        choice={choice}
        onDecide={onDecide}
      />
    )
    if (!part.agent) return card
    return (
      <div className="flex min-w-0 flex-col gap-1">
        <p className="text-xs text-muted-foreground">
          {t("tool.askedBy", { agent: part.agent })}
        </p>
        {card}
      </div>
    )
  }

  const running = live && !part.status
  const failed = part.status === "error" || part.status === "denied"
  const status: Status = running ? "running" : failed ? "error" : undefined
  const note = running
    ? t("tool.running")
    : part.status === "denied"
      ? t("tool.denied")
      : part.status === "error"
        ? t("tool.failed")
        : undefined
  const given = args(part.args)

  if (part.name === "delegate_task")
    return (
      <Subagent
        name={String(given.agent_name ?? "")}
        task={String(given.task ?? "")}
        steps={part.steps}
        result={part.result}
        status={status}
        note={note}
      />
    )

  const report = checks(json(part.result))
  if (report) return <TestResults found={report} />

  const trace = traceback(part.result ?? null)
  if (trace)
    return (
      <StackTrace trace={trace} note={part.name}>
        <CodeViewer
          title={t("tool.arguments")}
          code={command(part.args) ?? part.args ?? ""}
          language={given.code ? "python" : "json"}
        />
        <CodeViewer title={t("tool.result")} code={part.result ?? ""} />
      </StackTrace>
    )

  const run = command(part.args)
  if (run !== null)
    return (
      <Terminal
        title={run.split("\n").find((l) => l.trim()) ?? part.name ?? ""}
        name={part.name ?? ""}
        command={run}
        // Blender's tools take Python; a shell's take a command line.
        language={given.code ? "python" : "bash"}
        output={part.result ?? null}
        running={running}
        failed={failed}
        note={note}
      />
    )

  return (
    <Tool
      name={part.name}
      note={note}
      status={status}
      icon={part.sources ? GlobeIcon : undefined}
      args={part.args ?? ""}
      result={part.result}
    >
      {part.sources && <SourceLinks sources={part.sources} />}
    </Tool>
  )
}
