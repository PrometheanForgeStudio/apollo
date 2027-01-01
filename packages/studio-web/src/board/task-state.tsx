"use client"

import { useTranslation } from "react-i18next"
import { Badge } from "@workspace/ui/components/badge"
import { Progress } from "@workspace/ui/components/progress"
import { Spinner } from "@workspace/ui/components/spinner"
import type { Priority, Task } from "@workspace/studio-web/types/tasks"

export function PriorityBadge({ priority }: { priority: Priority }) {
  const { t } = useTranslation("studioWeb")
  return (
    <Badge variant={priority === "high" ? "destructive" : "outline"}>
      {t(`board.priorities.${priority}`)}
    </Badge>
  )
}

export function AgentState({ task }: { task: Task }) {
  const { t } = useTranslation("studioWeb")
  const agent = task.agent
  if (!agent) return null
  return (
    <div className="grid gap-1 text-xs text-muted-foreground">
      <span className="flex items-center gap-1.5">
        {agent.state === "running" ? <Spinner /> : null}
        <Badge
          variant={
            agent.state === "failed"
              ? "destructive"
              : agent.state === "waiting"
                ? "default"
                : "secondary"
          }
        >
          {t(`board.agent.${agent.state}`)}
        </Badge>
        <span className="min-w-0 truncate">{agent.step || agent.tool}</span>
      </span>
      {agent.total ? (
        <>
          <Progress value={(100 * agent.done) / agent.total} />
          <span>
            {t("board.steps", { done: agent.done, total: agent.total })}
          </span>
        </>
      ) : null}
    </div>
  )
}
