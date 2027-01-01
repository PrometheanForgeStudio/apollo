"use client"

import { useTranslation } from "react-i18next"
import { useDraggable } from "@dnd-kit/core"
import { BotIcon, GripVerticalIcon, UserIcon } from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import { AutoState } from "@workspace/studio-web/autopilot"
import type { Task } from "@workspace/studio-web/types/tasks"
import { AgentState, PriorityBadge } from "@workspace/studio-web/board/task-state"

export function TaskCard({
  task,
  role,
  waitsFor,
  open,
  stop,
}: {
  task: Task
  role?: string
  /** The titles of the tasks it waits for. */
  waitsFor: string
  open: () => void
  stop: () => void
}) {
  const { t } = useTranslation("studioWeb")
  const { attributes, listeners, setNodeRef, transform, isDragging } =
    useDraggable({ id: task.id })
  const subtasks = task.subtasks ?? []
  const facts = [
    subtasks.length
      ? t("board.subtaskCount", {
          done: subtasks.filter((s) => s.done).length,
          total: subtasks.length,
        })
      : "",
    task.criteria?.length
      ? t("board.criteriaCount", { count: task.criteria.length })
      : "",
    task.notes?.length
      ? t("board.noteCount", { count: task.notes.length })
      : "",
    task.assets?.length
      ? t("board.assetCount", { count: task.assets.length })
      : "",
  ].filter(Boolean)
  return (
    <Card
      ref={setNodeRef}
      size="sm"
      style={
        transform
          ? { transform: `translate(${transform.x}px, ${transform.y}px)` }
          : undefined
      }
      className={isDragging ? "relative z-10 opacity-80" : undefined}
    >
      <CardContent className="grid gap-2">
        <div className="flex items-start gap-1">
          <button
            type="button"
            className="min-w-0 flex-1 text-left text-sm font-medium break-words hover:underline"
            aria-label={t("board.open_task", { title: task.title })}
            onClick={open}
          >
            {task.title}
          </button>
          <Button
            type="button"
            size="icon-xs"
            variant="ghost"
            className="cursor-grab touch-none"
            aria-label={t("board.drag", { title: task.title })}
            {...attributes}
            {...listeners}
          >
            <GripVerticalIcon />
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          <code className="text-xs text-muted-foreground">{task.id}</code>
          {task.priority ? <PriorityBadge priority={task.priority} /> : null}
          {task.blocked ? (
            <Badge variant="destructive">{t("overview.blocked")}</Badge>
          ) : null}
          {task.waits_for.length ? (
            <Badge variant="outline">
              {t("overview.waitsFor", { title: waitsFor })}
            </Badge>
          ) : null}
        </div>
        {role || task.assignee ? (
          <div className="flex flex-wrap gap-2 text-xs">
            {task.assignee ? (
              <span className="flex items-center gap-1">
                <UserIcon className="size-3" />
                {task.assignee}
              </span>
            ) : null}
            {role ? (
              <span className="flex items-center gap-1">
                <BotIcon className="size-3" />
                {role}
              </span>
            ) : null}
          </div>
        ) : null}
        {/* A task that started by itself says more below, unless its agent is at work. */}
        {task.auto && task.agent?.state !== "running" ? null : (
          <AgentState task={task} />
        )}
        {task.auto ? <AutoState auto={task.auto} /> : null}
        {task.agent?.state === "running" ? (
          <Button type="button" size="xs" variant="outline" onClick={stop}>
            {t("board.stop")}
          </Button>
        ) : null}
        {facts.length ? (
          <span className="text-xs text-muted-foreground">
            {facts.join(" · ")}
          </span>
        ) : null}
      </CardContent>
    </Card>
  )
}
