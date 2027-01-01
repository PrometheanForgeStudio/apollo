"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Criteria, Team } from "@workspace/studio-web/task-editors"
import { PRIORITIES } from "@workspace/studio-web/board/columns"
import type { Task, TeamRole } from "@workspace/studio-web/types/tasks"
import { Field } from "@workspace/studio-web/board/field"
import { Subtasks } from "@workspace/studio-web/board/subtasks"
import type { Change } from "@workspace/studio-web/board/types"

export function DetailsTab({
  task,
  tasks,
  roles,
  change,
  onDelete,
}: {
  task: Task
  tasks: Task[]
  roles: TeamRole[]
  change: Change
  onDelete: () => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <>
      <Field
        aria-label={t("board.taskTitle")}
        maxLength={200}
        value={task.title}
        save={async (title) => (title.trim() ? change({ title }) : false)}
      />
      <div className="flex flex-wrap gap-2">
        <NativeSelect
          size="sm"
          aria-label={t("overview.statusOf", { title: task.title })}
          value={task.status}
          // A branch moves it: merged or discarded from the review.
          disabled={!!task.build}
          onChange={(e) =>
            void change({ status: e.target.value as Task["status"] })
          }
        >
          {(["todo", "doing", "done"] as const).map((s) => (
            <NativeSelectOption key={s} value={s}>
              {t(`overview.status.${s}`)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <NativeSelect
          size="sm"
          aria-label={t("board.priority")}
          value={task.priority ?? ""}
          onChange={(e) =>
            void change({
              priority: e.target.value as Task["priority"],
            })
          }
        >
          <NativeSelectOption value="">
            {t("board.noPriority")}
          </NativeSelectOption>
          {PRIORITIES.map((p) => (
            <NativeSelectOption key={p} value={p}>
              {t(`board.priorities.${p}`)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <div className="w-48">
          <Field
            aria-label={t("board.assignee")}
            maxLength={80}
            value={task.assignee ?? ""}
            save={(assignee) => change({ assignee })}
          />
        </div>
      </div>
      <Team
        task={task}
        tasks={tasks}
        roles={roles}
        save={(body) => void change(body)}
      />
      <Field
        multiline
        aria-label={t("board.detail")}
        maxLength={4000}
        value={task.detail ?? ""}
        save={(detail) => change({ detail })}
      />
      <Subtasks task={task} change={change} />
      <section className="grid gap-1">
        <h3 className="font-medium">{t("board.criteria")}</h3>
        <Criteria task={task} save={(criteria) => change({ criteria })} />
      </section>
      {task.notes?.length ? (
        <section className="grid gap-1">
          <h3 className="font-medium">{t("board.notes")}</h3>
          <ul className="list-disc pl-5 text-muted-foreground">
            {task.notes.map((note, i) => (
              <li key={i} className="break-words">
                {note.text}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <Button
        variant="destructive"
        className="justify-self-start"
        disabled={!!task.build}
        onClick={onDelete}
      >
        {t("board.delete")}
      </Button>
    </>
  )
}
