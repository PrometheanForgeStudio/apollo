"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { XIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Textarea } from "@workspace/ui/components/textarea"

import type { Task, TeamRole } from "@workspace/studio-web/types/tasks"

/** A task's acceptance criteria, edited one to a line. */
export function Criteria({
  task,
  save,
}: {
  task: Task
  save: (criteria: string[]) => Promise<boolean>
}) {
  const { t } = useTranslation(["studioWeb", "common"])
  const [text, setText] = React.useState<string | null>(null)
  if (text === null)
    return (
      <div className="grid justify-items-start gap-1 text-muted-foreground">
        {task.criteria?.length ? (
          <ul className="list-disc pl-5">
            {task.criteria.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        ) : null}
        <Button
          type="button"
          size="xs"
          variant="ghost"
          onClick={() => setText((task.criteria ?? []).join("\n"))}
        >
          {t(
            task.criteria?.length
              ? "overview.criteriaEdit"
              : "overview.criteriaAdd"
          )}
        </Button>
      </div>
    )
  return (
    <form
      className="grid gap-1"
      onSubmit={async (e) => {
        e.preventDefault()
        if (await save(text.split("\n").filter((line) => line.trim())))
          setText(null)
      }}
    >
      <Textarea
        aria-label={t("overview.criteriaOf", { title: task.title })}
        placeholder={t("overview.criteriaPlaceholder")}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex justify-end gap-2">
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => setText(null)}
        >
          {t("common:cancel")}
        </Button>
        <Button type="submit" size="sm" variant="outline">
          {t("common:save")}
        </Button>
      </div>
    </form>
  )
}

/** Who does a task and what it waits for. */
export function Team({
  task,
  tasks,
  roles,
  save,
}: {
  task: Task
  tasks: Task[]
  roles: TeamRole[]
  save: (change: Pick<Task, "role" | "depends_on">) => void
}) {
  const { t } = useTranslation("studioWeb")
  const depends = task.depends_on ?? []
  const titled = (id: string) => tasks.find((o) => o.id === id)?.title
  const others = tasks.filter(
    (o) => o.id !== task.id && o.status !== "done" && !depends.includes(o.id)
  )
  // A branch is already being built: its order no longer matters.
  const ordering = !task.build && task.status !== "done"
  return (
    <div className="flex flex-wrap items-center gap-2 py-1">
      <NativeSelect
        size="sm"
        aria-label={t("overview.roleOf", { title: task.title })}
        value={task.role ?? ""}
        onChange={(e) => save({ role: e.target.value })}
      >
        <NativeSelectOption value="">{t("overview.noRole")}</NativeSelectOption>
        {roles.map((role) => (
          <NativeSelectOption key={role.name} value={role.name}>
            {role.title}
          </NativeSelectOption>
        ))}
      </NativeSelect>
      {ordering && others.length ? (
        <NativeSelect
          size="sm"
          aria-label={t("overview.dependsOf", { title: task.title })}
          value=""
          onChange={(e) =>
            save({ depends_on: [...depends, e.target.value] })
          }
        >
          <NativeSelectOption value="">
            {t("overview.addDependency")}
          </NativeSelectOption>
          {others.map((o) => (
            <NativeSelectOption key={o.id} value={o.id}>
              {o.title}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      ) : null}
      {task.blocked ? (
        <Badge variant="destructive">{t("overview.blocked")}</Badge>
      ) : null}
      {ordering
        ? depends.filter(titled).map((id) => (
            <Button
              key={id}
              type="button"
              size="xs"
              variant="secondary"
              aria-label={t("overview.removeDependency", { title: titled(id) })}
              onClick={() =>
                save({ depends_on: depends.filter((d) => d !== id) })
              }
            >
              {t(
                task.waits_for.includes(id)
                  ? "overview.waitsFor"
                  : "overview.after",
                { title: titled(id) }
              )}
              <XIcon />
            </Button>
          ))
        : null}
    </div>
  )
}
