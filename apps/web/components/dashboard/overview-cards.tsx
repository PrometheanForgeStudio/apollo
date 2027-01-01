"use client"

import * as React from "react"
import Link from "next/link"
import { Trash2Icon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Textarea } from "@workspace/ui/components/textarea"

import { StatCard } from "@workspace/app-shell/dashboard/stat-card"
import { AutoState, AutoSwitch } from "@/components/studio/autopilot"
import { BuildButton } from "@/components/studio/build-button"
import { Muted, Problem, done, failed } from "@workspace/studio-web/ui"
import { studio, useStudio } from "@workspace/studio-web/api"
import type { Overview, Task, TeamRole } from "@/lib/studio/types"

const STATUSES: Task["status"][] = ["todo", "doing", "done"]
/** The brief and tasks take a row of their own, below the numbers. */
const WIDE = "order-last sm:col-span-2 lg:col-span-4"

const useOverview = () => useStudio<Overview>("/overview")

export function EngineCard() {
  const { t } = useTranslation("studio")
  const { data } = useOverview()
  const engine = data?.engine
  return (
    <StatCard
      title={t("overview.engine")}
      href="/settings/project/"
      value={
        data === undefined
          ? undefined
          : engine
            ? [t(`overview.engines.${engine.id}`), engine.version]
                .filter(Boolean)
                .join(" ")
            : data.folder
              ? t("overview.engineNone")
              : null
      }
    >
      {(["tests", "export", "build"] as const).map((kind) => {
        const result = data?.last[kind]
        if (!result) return null
        return (
          <p key={kind} className="text-xs text-muted-foreground">
            {t(`overview.last.${kind}${result.exit_code ? "Failed" : "Ok"}`, {
              when: new Date(result.at).toLocaleString(),
            })}
            {result.code
              ? ` · ${result.code.commit.slice(0, 7)}${result.code.uncommitted ? "+" : ""}`
              : ""}
            {result.current === false
              ? ` · ${t("overview.last.changedSince")}`
              : ""}
          </p>
        )
      })}
      {data?.folder && !engine ? (
        <p className="text-xs text-muted-foreground">
          {t("overview.engineNoneHint")}
        </p>
      ) : null}
    </StatCard>
  )
}

function BriefForm({ saved }: { saved: string }) {
  const { t } = useTranslation(["studio", "common"])
  const [value, setValue] = React.useState(saved)
  const [stored, setStored] = React.useState(saved)
  return (
    <form
      className="grid gap-2"
      onSubmit={async (e) => {
        e.preventDefault()
        try {
          await studio("/overview/brief", {
            method: "PUT",
            body: { text: value },
          })
          setStored(value)
          done(t("overview.briefSaved"))
        } catch (err) {
          failed(err)
        }
      }}
    >
      <Textarea
        aria-label={t("overview.brief")}
        placeholder={t("overview.briefPlaceholder")}
        value={value}
        maxLength={20000}
        onChange={(e) => setValue(e.target.value)}
        className="min-h-32"
      />
      <Button
        type="submit"
        variant="outline"
        className="justify-self-end"
        disabled={value === stored}
      >
        {t("common:save")}
      </Button>
    </form>
  )
}

export function BriefCard() {
  const { t } = useTranslation("studio")
  const { data, error } = useOverview()
  return (
    <Card className={WIDE}>
      <CardHeader>
        <CardTitle>{t("overview.brief")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2">
        <Problem error={error} />
        {data?.folder ? (
          <BriefForm saved={data.brief} />
        ) : data ? (
          <>
            <Muted>{t("overview.noFolder")}</Muted>
            <Button
              variant="outline"
              className="justify-self-start"
              render={<Link href="/settings/project/" />}
              nativeButton={false}
            >
              {t("overview.openFolder")}
            </Button>
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}

/** A task's acceptance criteria, edited one to a line. */
export function Criteria({
  task,
  save,
}: {
  task: Task
  save: (criteria: string[]) => Promise<boolean>
}) {
  const { t } = useTranslation(["studio", "common"])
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
  const { t } = useTranslation("studio")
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

export function TasksCard() {
  const { t } = useTranslation("studio")
  // Tasks that start by themselves change with nobody clicking.
  const { data, error, reload } = useStudio<Overview>("/overview", 4000)
  const [title, setTitle] = React.useState("")
  const roles = useStudio<TeamRole[]>("/team").data ?? []
  if (!data?.folder) {
    // The brief card already says to open a folder.
    return error ? <Problem error={error} /> : null
  }
  const change = async (path: string, method: string, body?: unknown) => {
    try {
      await studio(`/overview/tasks${path}`, { method, body })
      reload()
      return true
    } catch (e) {
      failed(e)
      return false
    }
  }
  return (
    <Card className={WIDE}>
      <CardHeader>
        <CardTitle>{t("overview.tasks")}</CardTitle>
        <CardAction>
          <Button
            size="sm"
            variant="ghost"
            nativeButton={false}
            render={<Link href="/board/">{t("board.open")}</Link>}
          />
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-3">
        <Problem error={error} />
        <AutoSwitch autopilot={data.autopilot} reload={reload} />
        <form
          className="flex gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            if (await change("", "POST", { title })) setTitle("")
          }}
        >
          <Input
            aria-label={t("overview.newTask")}
            placeholder={t("overview.newTask")}
            value={title}
            maxLength={200}
            onChange={(e) => setTitle(e.target.value)}
          />
          <Button type="submit" variant="outline" disabled={!title.trim()}>
            {t("overview.add")}
          </Button>
        </form>
        {data.tasks.length ? (
          <ul className="grid gap-2">
            {data.tasks.map((task) => (
              <li key={task.id} className="flex items-start gap-2">
                <NativeSelect
                  size="sm"
                  aria-label={t("overview.statusOf", { title: task.title })}
                  value={task.status}
                  onChange={(e) =>
                    change(`/${task.id}`, "PATCH", { status: e.target.value })
                  }
                >
                  {STATUSES.map((s) => (
                    <NativeSelectOption key={s} value={s}>
                      {t(`overview.status.${s}`)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                <div className="min-w-0 flex-1 text-sm break-words">
                  <span
                    className={
                      task.status === "done"
                        ? "text-muted-foreground line-through"
                        : undefined
                    }
                  >
                    {task.title}
                  </span>
                  {task.detail ? (
                    <span className="line-clamp-2 text-muted-foreground">
                      {task.detail}
                    </span>
                  ) : null}
                  <Team
                    task={task}
                    tasks={data.tasks}
                    roles={roles}
                    save={(body) => void change(`/${task.id}`, "PATCH", body)}
                  />
                  {task.auto ? <AutoState auto={task.auto} /> : null}
                  <Criteria
                    task={task}
                    save={(criteria) =>
                      change(`/${task.id}`, "PATCH", { criteria })
                    }
                  />
                </div>
                {task.build ? (
                  <Button
                    size="sm"
                    nativeButton={false}
                    render={
                      <Link href={`/build/?id=${task.build}`}>
                        {t("build.review")}
                      </Link>
                    }
                  />
                ) : null}
                {task.status === "done" ||
                (task.waits_for.length && !task.build) ? null : (
                  <BuildButton
                    task={task}
                    brief={data.brief}
                    folder={data.folder!}
                  />
                )}
                <Button
                  size="icon-sm"
                  variant="ghost"
                  aria-label={t("overview.remove", { title: task.title })}
                  disabled={!!task.build}
                  onClick={() => change(`/${task.id}`, "DELETE")}
                >
                  <Trash2Icon />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <Muted>{t("overview.noTasks")}</Muted>
        )}
      </CardContent>
    </Card>
  )
}
