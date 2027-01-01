"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import { type DragEndEvent } from "@dnd-kit/core"
import { PlusIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { AutoSwitch } from "@/components/studio/autopilot"
import { TaskSheet } from "@/components/studio/board-sheet"
import { prepareTask } from "@/components/studio/start-task"
import { useStudio } from "@workspace/studio-web/api"
import type { Overview, Task, TeamRole } from "@/lib/studio/types"
import { BoardFilters } from "@/components/studio/board/board-filters"
import {
  columnOf,
  refusal,
  type Column,
} from "@/components/studio/board/columns"
import { Lanes } from "@/components/studio/board/lanes"
import { NewTask } from "@/components/studio/board/new-task"
import { useBoardFilters } from "@/components/studio/board/use-board-filters"
import { useTaskActions } from "@/components/studio/board/use-task-actions"

export function Board() {
  const { t } = useTranslation(["studio", "common"])
  const router = useRouter()
  const selected = useSearchParams().get("task")
  const { data, error, reload } = useStudio<
    Pick<Overview, "folder" | "brief" | "tasks" | "autopilot">
  >("/board", 3000)
  const roles = useStudio<TeamRole[]>("/team").data ?? []
  const filters = useBoardFilters()
  const [adding, setAdding] = React.useState(false)
  const [starting, setStarting] = React.useState<string | null>(null)
  const { change, send, stop } = useTaskActions(reload)

  if (!data) return <Problem error={error} />
  if (!data.folder) return <Muted>{t("overview.noFolder")}</Muted>

  const tasks = data.tasks
  const titled = (name?: string) =>
    roles.find((r) => r.name === name)?.title ?? name
  const shown = filters.matching(tasks)

  const dispatch = (task: Task) => {
    const why = refusal(task, "agent")
    if (why) failed(new Error(t(`board.refused.${why}`)))
    else setStarting(task.id)
  }

  const drop = ({ active, over }: DragEndEvent) => {
    const task = tasks.find((x) => x.id === active.id)
    const to = over?.id as Column | undefined
    if (!task || !to || columnOf(task) === to) return
    if (to === "agent") return dispatch(task)
    const why = refusal(task, to)
    if (why) return failed(new Error(t(`board.refused.${why}`)))
    const status =
      to === "done" ? "done" : to === "backlog" ? "todo" : ("doing" as const)
    void change(`/${task.id}`, "PATCH", { status })
  }

  const open = (id: string | null) =>
    router.replace(id ? `/board/?task=${id}` : "/board/", { scroll: false })
  const current = tasks.find((x) => x.id === selected)

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <PageTitle title={t("board.title")} description={t("board.description")}>
        <Button onClick={() => setAdding(true)}>
          <PlusIcon data-icon="inline-start" />
          {t("board.new")}
        </Button>
      </PageTitle>
      <Problem error={error} />
      <AutoSwitch autopilot={data.autopilot} reload={reload} />
      <BoardFilters tasks={tasks} titled={titled} filters={filters} />
      <Lanes
        tasks={tasks}
        shown={shown}
        titled={titled}
        drop={drop}
        open={open}
        stop={stop}
      />
      {current ? (
        <TaskSheet
          key={current.id}
          task={current}
          tasks={tasks}
          roles={roles}
          onClose={() => open(null)}
          change={(body) => change(`/${current.id}`, "PATCH", body)}
          remove={async () => {
            if (await change(`/${current.id}`, "DELETE")) open(null)
          }}
          start={() => dispatch(current)}
          stop={() => stop(current)}
          send={async (text) => {
            try {
              await send(current.agent!.conversation_id, text)
              done(t("board.sent"))
              reload()
              return true
            } catch (e) {
              failed(e)
              return false
            }
          }}
        />
      ) : null}
      {adding ? (
        <NewTask
          tasks={tasks}
          roles={roles}
          onClose={() => setAdding(false)}
          add={(body) => change("", "POST", body)}
        />
      ) : null}
      <Confirm
        open={starting !== null}
        title={t("board.startTitle")}
        description={t("board.startDescription")}
        action={t("board.start")}
        onClose={() => setStarting(null)}
        onConfirm={async () => {
          const task = tasks.find((x) => x.id === starting)
          if (!task) return
          const { chat, ask } = await prepareTask(
            t,
            task,
            data.brief,
            data.folder!,
            true
          )
          await send(chat, ask)
          done(t("board.started"))
          reload()
        }}
      />
    </div>
  )
}
