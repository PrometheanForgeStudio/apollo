"use client"

import { useTranslation } from "react-i18next"
import {
  BotIcon,
  CheckIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  CircleXIcon,
  FlaskConicalIcon,
  GlobeIcon,
  LoaderCircleIcon,
  ShieldQuestionIcon,
  TerminalIcon,
  WrenchIcon,
  XIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemMedia,
  ItemTitle,
} from "@workspace/ui/components/item"
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import { CodeViewer } from "@/components/assistant/code-viewer"
import {
  args,
  checks,
  command,
  json,
  traceback,
  type Check,
  type Trace as Traceback,
} from "@/components/assistant/results"
import { SourceLinks } from "@/components/assistant/sources"
import type { ChatPart } from "@/components/assistant/use-chat"

type Status = "running" | "error" | undefined

function Line({
  icon: Icon,
  title,
  note,
  status,
  mono,
}: {
  icon: typeof WrenchIcon
  title: string
  note?: string
  status?: Status
  mono?: boolean
}) {
  return (
    <TraceLine status={status}>
      <TraceIcon>
        <Icon className={Icon === LoaderCircleIcon ? "animate-spin" : ""} />
      </TraceIcon>
      <TraceTitle className={mono ? "font-mono" : undefined}>
        {title}
      </TraceTitle>
      {note && <TraceDescription>{note}</TraceDescription>}
    </TraceLine>
  )
}

/** A question before a tool runs. What it would do is shown: nobody should approve blind. */
function Confirmation({
  part,
  choice,
  onDecide,
}: {
  part: ChatPart
  choice?: boolean
  onDecide: (approved: boolean) => void
}) {
  const { t } = useTranslation("assistant")
  return (
    <div className="flex w-full min-w-0 flex-col gap-2">
      <Item variant="outline" size="sm">
        <ItemMedia variant="icon">
          <ShieldQuestionIcon />
        </ItemMedia>
        <ItemContent>
          <ItemTitle className="font-mono break-all">{part.name}</ItemTitle>
          <ItemDescription>{t("tool.waiting")}</ItemDescription>
        </ItemContent>
        <ItemActions>
          <Button
            size="sm"
            variant={choice === false ? "destructive" : "outline"}
            aria-pressed={choice === false}
            onClick={() => onDecide(false)}
          >
            {t("tool.deny")}
          </Button>
          <Button
            size="sm"
            variant={choice === false ? "outline" : "default"}
            aria-pressed={choice === true}
            onClick={() => onDecide(true)}
          >
            {t("tool.approve")}
          </Button>
        </ItemActions>
      </Item>
      <CodeViewer title={t("tool.arguments")} code={part.args} />
    </div>
  )
}

export function TestResults({ found }: { found: Check[] }) {
  const { t } = useTranslation("assistant")
  const failed = found.filter((c) => c.status === "fail")
  const errors = failed.filter((c) => c.severity === "error")
  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <Line
          icon={FlaskConicalIcon}
          status={errors.length ? "error" : undefined}
          title={t("tests.title", {
            count: found.length,
            failed: failed.length,
          })}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent>
        <Trace>
          {found.map((check, i) => (
            <Line
              key={i}
              icon={check.status === "fail" ? XIcon : CheckIcon}
              status={
                check.status === "fail" && check.severity === "error"
                  ? "error"
                  : undefined
              }
              title={check.label}
              note={
                check.status === "skip" ? t("tests.skipped") : check.message
              }
            />
          ))}
        </Trace>
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}

export function StackTrace({
  trace,
  note,
  children,
}: {
  trace: Traceback
  note?: string
  children?: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <Line
          icon={CircleXIcon}
          status="error"
          title={t("trace.failed", { error: trace.error })}
          note={note}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        <div className="flex flex-col gap-2 rounded-md bg-muted p-3 font-mono text-xs">
          <p className="break-all text-destructive">{trace.error}</p>
          <ol>
            {trace.frames.map((frame, i) => (
              <li
                key={i}
                className={
                  frame.includes("site-packages")
                    ? "break-all"
                    : "break-all text-foreground"
                }
              >
                {frame}
              </li>
            ))}
          </ol>
        </div>
        {children}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}

/** A command or script, with its output as it comes. */
export function Terminal({
  title,
  name,
  command,
  language,
  output,
  running,
  failed,
  note,
}: {
  title: string
  name?: string
  command?: string
  language?: string
  output: string | null
  running?: boolean
  failed?: boolean
  note?: string
}) {
  const { t } = useTranslation("assistant")
  return (
    // Open while it runs, so the output is seen as it comes.
    <TraceCollapsible key={String(running)} defaultOpen={running}>
      <TraceCollapsibleTrigger>
        <Line
          mono
          icon={
            running ? LoaderCircleIcon : failed ? CircleAlertIcon : TerminalIcon
          }
          status={running ? "running" : failed ? "error" : undefined}
          title={title}
          note={note}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        {command && (
          <CodeViewer title={name} code={command} language={language} lines />
        )}
        {output !== null && (
          <CodeViewer title={t("tool.result")} code={output} />
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}

/** A tool the model called, drawn for the kind of work it did. */
export function ToolCall({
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
  if (waiting)
    return <Confirmation part={part} choice={choice} onDecide={onDecide} />

  const running = live && !part.status
  const failed = part.status === "error" || part.status === "denied"
  const status: Status = running ? "running" : failed ? "error" : undefined
  const state = running
    ? t("tool.running")
    : part.status === "denied"
      ? t("tool.denied")
      : part.status === "error"
        ? t("tool.failed")
        : undefined
  const icon = (fallback: typeof WrenchIcon) =>
    running ? LoaderCircleIcon : failed ? CircleAlertIcon : fallback
  const given = args(part.args)

  if (part.name === "delegate_task")
    return (
      <TraceCollapsible key={String(running)} defaultOpen={running}>
        <TraceCollapsibleTrigger>
          <Line
            icon={icon(BotIcon)}
            status={status}
            title={t("subagent", { name: String(given.agent_name ?? "") })}
            note={state}
          />
        </TraceCollapsibleTrigger>
        <TraceCollapsibleContent keepMounted className="flex flex-col gap-3">
          <p className="text-sm">{String(given.task ?? "")}</p>
          <Trace>
            {part.steps?.map((step, i) => (
              <Line
                key={i}
                mono
                icon={
                  step.status === "running"
                    ? LoaderCircleIcon
                    : step.status === "error"
                      ? CircleXIcon
                      : CircleCheckIcon
                }
                status={
                  step.status === "done"
                    ? undefined
                    : (step.status ?? "running")
                }
                title={step.name}
              />
            ))}
          </Trace>
          {part.result && <p className="text-sm">{part.result}</p>}
        </TraceCollapsibleContent>
      </TraceCollapsible>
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
        note={state}
      />
    )

  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <Line
          mono
          icon={icon(part.sources ? GlobeIcon : CircleCheckIcon)}
          status={status}
          title={part.name}
          note={state}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        {part.sources && <SourceLinks sources={part.sources} />}
        <CodeViewer
          title={t("tool.arguments")}
          code={part.args ?? ""}
          language="json"
        />
        {part.result != null && (
          <CodeViewer title={t("tool.result")} code={part.result} />
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
