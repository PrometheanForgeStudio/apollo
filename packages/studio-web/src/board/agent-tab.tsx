"use client"

import * as React from "react"
import Link from "next/link"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Textarea } from "@workspace/ui/components/textarea"
import { AgentState } from "@workspace/studio-web/board/task-state"
import { Muted } from "@workspace/studio-web/ui"
import type { Task } from "@workspace/studio-web/types/tasks"
import { useCalls } from "@workspace/studio-web/board/use-calls"

export function AgentTab({
  task,
  start,
  stop,
  send,
  reviewHref,
}: {
  task: Task
  start: () => void
  stop: () => void
  send: (text: string) => Promise<boolean>
  reviewHref: (build: string) => string
}) {
  const { t } = useTranslation("studioWeb")
  const [text, setText] = React.useState("")
  const agent = task.agent
  const running = agent?.state === "running"
  // A reply while the chat waits is its status, too: keep looking.
  const calls = useCalls(
    agent?.conversation_id,
    running || agent?.state === "waiting"
  )
  const review = task.build ? (
    <Button
      variant="outline"
      nativeButton={false}
      render={
        <Link href={reviewHref(task.build)}>{t("board.review")}</Link>
      }
    />
  ) : null
  if (!agent)
    return (
      <div className="grid justify-items-start gap-2">
        <Muted>{t("board.noAgent")}</Muted>
        {task.status === "done" ? null : (
          <Button onClick={start}>{t("board.start")}</Button>
        )}
        {review}
      </div>
    )
  return (
    <div className="grid gap-3">
      <AgentState task={task} />
      <h3 className="font-medium">{t("board.activity")}</h3>
      {calls.length ? (
        <ul className="grid gap-1 font-mono text-xs">
          {calls.map((call) => (
            <li key={call.id} className="flex gap-2">
              <span className="min-w-0 flex-1 break-all">{call.name}</span>
              <span className="text-muted-foreground">{call.status}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Muted>{t("board.noActivity")}</Muted>
      )}
      <div className="flex flex-wrap gap-2">
        {running ? (
          <Button variant="outline" onClick={stop}>
            {t("board.stop")}
          </Button>
        ) : null}
        <Button
          variant="outline"
          nativeButton={false}
          render={
            <Link href={`/assistant/?chat=${agent.conversation_id}`}>
              {t("board.chat")}
            </Link>
          }
        />
        {review}
      </div>
      {running ? null : (
        <form
          className="grid gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            if (await send(text.trim())) setText("")
          }}
        >
          <Textarea
            aria-label={t("board.prompt")}
            placeholder={t("board.prompt")}
            maxLength={4000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <Button
            type="submit"
            className="justify-self-end"
            disabled={!text.trim()}
          >
            {t("board.send")}
          </Button>
        </form>
      )}
    </div>
  )
}
