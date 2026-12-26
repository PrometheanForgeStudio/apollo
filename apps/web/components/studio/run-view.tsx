"use client"

import * as React from "react"
import Link from "next/link"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Progress } from "@workspace/ui/components/progress"

import { formatDuration } from "@/lib/format"
import { apiUrl, runHref, studio, useStudio } from "@/lib/studio/api"
import type { Run } from "@/lib/studio/types"
import { parseServerTime } from "@/lib/time"
import { StatusBadge } from "./badges"
import { Confirm, Muted, Problem, done, failed } from "./common"
import { FileGrid, repoFile } from "./file-preview"

export function elapsed(run: Run): string {
  if (!run.started_at) return "—"
  const end = run.ended_at
    ? parseServerTime(run.ended_at).getTime()
    : Date.now()
  const seconds = Math.max(
    0,
    Math.round((end - parseServerTime(run.started_at).getTime()) / 1000)
  )
  return seconds < 60 ? `${seconds}s` : formatDuration(seconds)
}

/** The log as the server streams it: appended to, without terminal colours or overwritten lines. */
function useLog(id: string, restart: string) {
  const [log, setLog] = React.useState({ id, text: "" })
  React.useEffect(() => {
    let text = ""
    const source = new EventSource(apiUrl(`/runs/${id}/log`))
    source.addEventListener("log", (e) => {
      text = (text + JSON.parse(e.data as string)).slice(-200_000)
      // eslint-disable-next-line no-control-regex
      setLog({
        id,
        text: text
          .replace(/\x1b\[[0-9;]*m/g, "")
          .replace(/[^\n]*\r(?!\n)/g, ""),
      })
    })
    // The server ends the stream with the run; don't reconnect and replay it.
    const stop = (e: MessageEvent) => {
      const status = (JSON.parse(e.data as string) as Run | null)?.status
      if (status !== "running" && status !== "queued") source.close()
    }
    source.addEventListener("status", stop)
    source.onerror = () => source.close()
    return () => source.close()
  }, [id, restart])
  return log.id === id ? log.text : ""
}

export function RunView({
  id,
  compact = false,
  onFinished,
}: {
  id: string
  compact?: boolean
  onFinished?: () => void
}) {
  const { data, error, reload } = useStudio<{
    run: Run
    outputs: { files: { path: string; size: number }[] }
  }>(`/runs/${id}`, 2000)
  const run = data?.run
  // A queued run has no process yet: open the stream again once it starts.
  const log = useLog(id, run?.status === "queued" ? "queued" : "started")
  const [asking, setAsking] = React.useState<"cancel" | "run-now" | null>(null)
  const box = React.useRef<HTMLPreElement>(null)
  const status = run?.status
  const before = React.useRef(status)

  React.useEffect(() => {
    const el = box.current
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 80)
      el.scrollTop = el.scrollHeight
  }, [log])
  React.useEffect(() => {
    if (
      (before.current === "running" || before.current === "queued") &&
      status &&
      status !== "running" &&
      status !== "queued"
    )
      onFinished?.()
    before.current = status
  }, [status, onFinished])

  if (!run)
    return (
      <Card>
        <CardContent>
          {error ? <Problem error={error} /> : <Muted>Loading the run…</Muted>}
        </CardContent>
      </Card>
    )
  const active = run.status === "running" || run.status === "queued"

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
          <StatusBadge status={run.status} />
          <span>{elapsed(run)}</span>
          {run.exit_code !== null && run.exit_code !== 0 ? (
            <span className="text-destructive">exit {run.exit_code}</span>
          ) : null}
        </CardTitle>
        <CardDescription className="font-mono text-xs break-all">
          {run.title}
        </CardDescription>
        <CardAction className="flex gap-2">
          {compact ? (
            <Button
              size="sm"
              variant="ghost"
              nativeButton={false}
              render={<Link href={runHref(id)} />}
            >
              Open
            </Button>
          ) : null}
          {run.status === "queued" ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => setAsking("run-now")}
            >
              Run now
            </Button>
          ) : null}
          {active ? (
            <Button
              size="sm"
              variant="destructive"
              onClick={() => setAsking("cancel")}
            >
              Stop
            </Button>
          ) : null}
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-3">
        {run.status === "queued" ? (
          <Muted>Waiting for other heavy work to finish.</Muted>
        ) : null}
        {run.status === "running" ? (
          <RunProgress run={run} className="w-full" />
        ) : null}
        {run.status === "lost" ? (
          <Muted>
            The process ended without saying how, for example after a restart of
            the machine.
          </Muted>
        ) : null}
        <pre
          ref={box}
          className={`overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-xs whitespace-pre-wrap ${compact ? "max-h-56" : "max-h-[60vh]"}`}
        >
          {log || "No output yet."}
        </pre>
        {data.outputs.files.length > 0 ? (
          <FileGrid
            files={data.outputs.files.map((f) => repoFile(f.path, f.size))}
          />
        ) : null}
      </CardContent>
      <Confirm
        open={asking !== null}
        title={asking === "cancel" ? "Stop this run?" : "Run it now?"}
        description={
          asking === "cancel"
            ? "Its processes are asked to end. Finished stages are kept, and the asset version can be resumed."
            : "Another heavy run is using this machine. Running two at once can exhaust its memory."
        }
        action={asking === "cancel" ? "Stop the run" : "Run now"}
        destructive={asking === "cancel"}
        onClose={() => setAsking(null)}
        onConfirm={async () => {
          try {
            await studio(`/runs/${id}/${asking}`, { method: "POST" })
            done(asking === "cancel" ? "Stopping" : "Started")
            reload()
          } catch (e) {
            failed(e)
          }
        }}
      />
    </Card>
  )
}

function timeLeft(progress: NonNullable<Run["progress"]>): string | null {
  const slow = progress.slow ? "taking longer than usual" : null
  const seconds = progress.remaining_s
  if (seconds === null || seconds === undefined)
    return slow ?? (progress.remaining ? `${progress.remaining} left` : null)
  const time = seconds < 60 ? "a minute" : formatDuration(seconds)
  const bound = progress.at_least
    ? "at least"
    : seconds < 60
      ? "less than"
      : "about"
  const left = `${bound} ${time} left${progress.until_approval ? " until your approval" : ""}`
  return slow ? `${slow}, ${left}` : left
}

export function RunProgress({
  run,
  className = "w-56",
}: {
  run: Run
  className?: string
}) {
  if (run.queue_position)
    return (
      <span className="text-xs text-muted-foreground">
        number {run.queue_position} in line
      </span>
    )
  const progress = run.status === "running" ? run.progress : null
  if (!progress) return null
  const under = [progress.detail, timeLeft(progress)].filter(Boolean)
  return (
    <div className={`grid gap-1 ${className}`}>
      {progress.fraction !== null ? (
        <Progress value={Math.round(progress.fraction * 100)} />
      ) : null}
      <span className="truncate text-[11px] text-muted-foreground">
        {progress.label}
      </span>
      {under.length ? (
        <span className="text-[11px] whitespace-normal text-muted-foreground">
          {under.join(" · ")}
        </span>
      ) : null}
    </div>
  )
}
