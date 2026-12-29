"use client"

import * as React from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  pointerWithin,
  rectIntersection,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type CollisionDetection,
  type DragEndEvent,
} from "@dnd-kit/core"
import {
  BotIcon,
  GripVerticalIcon,
  PlusIcon,
  UserIcon,
  XIcon,
} from "lucide-react"

import { api, errorMessage } from "@workspace/api-client"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Progress } from "@workspace/ui/components/progress"
import { Spinner } from "@workspace/ui/components/spinner"
import { Textarea } from "@workspace/ui/components/textarea"

import { Confirm, Muted, PageTitle, Problem, done, failed } from "./common"
import { AutoState, AutoSwitch } from "./autopilot"
import { TaskSheet } from "./board-sheet"
import { prepareTask } from "./start-task"
import { studio, useStudio } from "@/lib/studio/api"
import type { Overview, Priority, Task, TeamRole } from "@/lib/studio/types"

const COLUMNS = ["backlog", "progress", "agent", "review", "done"] as const
type Column = (typeof COLUMNS)[number]
export const PRIORITIES: Priority[] = ["low", "medium", "high"]

/** Where a task shows. Only todo, doing and done are stored; the rest is its agent's doing. */
function columnOf(task: Task): Column {
  if (task.status === "done") return "done"
  const state = task.agent?.state
  if (state === "running" || state === "waiting") return "agent"
  if (state) return "review"
  return task.status === "doing" ? "progress" : "backlog"
}

/** Why a task can't be dropped on a column, or null when it can. */
function refusal(task: Task, to: Column) {
  const state = task.agent?.state
  if (to === "review") return "review" as const
  if (state === "running" || state === "waiting") return "running" as const
  if (to === "done")
    return task.build
      ? ("merge" as const)
      : task.waits_for.length
        ? ("waits" as const)
        : null
  if (to === "backlog") return task.build ? ("branch" as const) : null
  if (task.waits_for.length && !task.build) return "waits" as const
  if (state) return "replied" as const
  if (to === "agent" && task.blocked) return "blocked" as const
  return null
}

/** The column under the pointer; with the keyboard, the one the card is over. */
const under: CollisionDetection = (args) =>
  args.pointerCoordinates ? pointerWithin(args) : rectIntersection(args)

/** Higher first; equal ones keep the list's order, as the autopilot takes them. */
const rank = (task: Task) =>
  task.priority ? PRIORITIES.indexOf(task.priority) : -1

export function PriorityBadge({ priority }: { priority: Priority }) {
  const { t } = useTranslation("studio")
  return (
    <Badge variant={priority === "high" ? "destructive" : "outline"}>
      {t(`board.priorities.${priority}`)}
    </Badge>
  )
}

export function AgentState({ task }: { task: Task }) {
  const { t } = useTranslation("studio")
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

function TaskCard({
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
  const { t } = useTranslation("studio")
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

function Lane({
  column,
  count,
  children,
}: {
  column: Column
  count: number
  children: React.ReactNode
}) {
  const { t } = useTranslation("studio")
  const { setNodeRef, isOver } = useDroppable({ id: column })
  return (
    <section
      ref={setNodeRef}
      aria-label={t(`board.columns.${column}`)}
      className={`flex w-72 shrink-0 flex-col gap-2 rounded-xl border p-2 ${
        isOver ? "bg-muted" : "bg-muted/30"
      } ${column === "agent" && count ? "border-primary" : ""}`}
    >
      <h2 className="flex items-center gap-2 px-1 text-sm font-semibold">
        {t(`board.columns.${column}`)}
        <Badge variant="secondary">{count}</Badge>
      </h2>
      {children}
      {count ? null : <Muted>{t("board.empty")}</Muted>}
    </section>
  )
}

function NewTask({
  tasks,
  roles,
  onClose,
  add,
}: {
  tasks: Task[]
  roles: TeamRole[]
  onClose: () => void
  add: (body: Record<string, string | string[]>) => Promise<boolean>
}) {
  const { t } = useTranslation("studio")
  const [form, setForm] = React.useState({
    title: "",
    detail: "",
    priority: "",
    role: "",
  })
  const set = (key: keyof typeof form) => (value: string) =>
    setForm((f) => ({ ...f, [key]: value }))
  const [depends, setDepends] = React.useState<string[]>([])
  const open = tasks.filter(
    (x) => x.status !== "done" && !depends.includes(x.id)
  )
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("board.new")}</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={async (e) => {
            e.preventDefault()
            if (await add({ ...form, depends_on: depends })) onClose()
          }}
        >
          <Input
            aria-label={t("board.taskTitle")}
            placeholder={t("board.taskTitle")}
            maxLength={200}
            value={form.title}
            onChange={(e) => set("title")(e.target.value)}
          />
          <Textarea
            aria-label={t("board.detail")}
            placeholder={t("board.detail")}
            maxLength={4000}
            value={form.detail}
            onChange={(e) => set("detail")(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <NativeSelect
              aria-label={t("board.priority")}
              value={form.priority}
              onChange={(e) => set("priority")(e.target.value)}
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
            <NativeSelect
              aria-label={t("overview.roleOf", { title: form.title })}
              value={form.role}
              onChange={(e) => set("role")(e.target.value)}
            >
              <NativeSelectOption value="">
                {t("overview.noRole")}
              </NativeSelectOption>
              {roles.map((r) => (
                <NativeSelectOption key={r.name} value={r.name}>
                  {r.title}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            {open.length ? (
              <NativeSelect
                aria-label={t("overview.dependsOf", { title: form.title })}
                value=""
                onChange={(e) => setDepends([...depends, e.target.value])}
              >
                <NativeSelectOption value="">
                  {t("overview.addDependency")}
                </NativeSelectOption>
                {open.map((x) => (
                  <NativeSelectOption key={x.id} value={x.id}>
                    {x.title}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            ) : null}
          </div>
          {depends.length ? (
            <div className="flex flex-wrap gap-1">
              {depends.map((id) => {
                const title = tasks.find((x) => x.id === id)?.title ?? id
                return (
                  <Button
                    key={id}
                    type="button"
                    size="xs"
                    variant="secondary"
                    aria-label={t("overview.removeDependency", { title })}
                    onClick={() => setDepends(depends.filter((d) => d !== id))}
                  >
                    {t("overview.after", { title })}
                    <XIcon />
                  </Button>
                )
              })}
            </div>
          ) : null}
          <Button
            type="submit"
            className="justify-self-end"
            disabled={!form.title.trim()}
          >
            {t("board.create")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function Board() {
  const { t } = useTranslation(["studio", "common"])
  const router = useRouter()
  const selected = useSearchParams().get("task")
  const { data, error, reload } = useStudio<
    Pick<Overview, "folder" | "brief" | "tasks" | "autopilot">
  >("/board", 3000)
  const roles = useStudio<TeamRole[]>("/team").data ?? []
  const [search, setSearch] = React.useState("")
  const [role, setRole] = React.useState<string | null>(null)
  const [priority, setPriority] = React.useState("")
  const [person, setPerson] = React.useState("")
  const [adding, setAdding] = React.useState(false)
  const [starting, setStarting] = React.useState<string | null>(null)
  const searchBox = React.useRef<HTMLInputElement>(null)
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor)
  )

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        searchBox.current?.focus()
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])

  if (!data) return <Problem error={error} />
  if (!data.folder) return <Muted>{t("overview.noFolder")}</Muted>

  const tasks = data.tasks
  const titled = (name?: string) =>
    roles.find((r) => r.name === name)?.title ?? name
  const used = [
    ...new Set(tasks.map((x) => x.role).filter(Boolean)),
  ] as string[]
  const people = [
    ...new Set(tasks.map((x) => x.assignee).filter(Boolean)),
  ] as string[]
  const words = search.trim().toLowerCase()
  const shown = tasks.filter(
    (x) =>
      (role === null || x.role === role) &&
      (!priority || x.priority === priority) &&
      (!person || x.assignee === person) &&
      (!words ||
        [x.title, x.id, x.detail, ...(x.assets ?? [])]
          .join(" ")
          .toLowerCase()
          .includes(words))
  )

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

  const send = async (chat: string, text: string) => {
    const sent = await api.POST(
      "/api/ai/conversations/{conversation_id}/messages",
      { params: { path: { conversation_id: chat } }, body: { text } }
    )
    if (sent.error) throw new Error(errorMessage(sent.error, t("board.failed")))
  }

  const stop = async (task: Task) => {
    if (!task.agent) return
    const stopped = await api.POST(
      "/api/ai/conversations/{conversation_id}/stop",
      {
        params: { path: { conversation_id: task.agent.conversation_id } },
      }
    )
    if (stopped.error)
      failed(new Error(errorMessage(stopped.error, t("board.failed"))))
    reload()
  }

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
      <div className="flex flex-wrap items-center gap-2">
        <Input
          ref={searchBox}
          type="search"
          className="w-64"
          aria-label={t("board.search")}
          placeholder={t("board.search")}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {used.length ? (
          <div
            role="group"
            aria-label={t("board.roles")}
            className="flex flex-wrap gap-1"
          >
            {[null, ...used].map((name) => (
              <Button
                key={name ?? ""}
                size="sm"
                variant={role === name ? "default" : "outline"}
                aria-pressed={role === name}
                onClick={() => setRole(name)}
              >
                {name === null ? t("board.all") : titled(name)}
              </Button>
            ))}
          </div>
        ) : null}
        <NativeSelect
          size="sm"
          aria-label={t("board.priority")}
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
        >
          <NativeSelectOption value="">
            {t("board.anyPriority")}
          </NativeSelectOption>
          {PRIORITIES.map((p) => (
            <NativeSelectOption key={p} value={p}>
              {t(`board.priorities.${p}`)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        {people.length ? (
          <NativeSelect
            size="sm"
            aria-label={t("board.assignee")}
            value={person}
            onChange={(e) => setPerson(e.target.value)}
          >
            <NativeSelectOption value="">
              {t("board.anyone")}
            </NativeSelectOption>
            {people.map((name) => (
              <NativeSelectOption key={name} value={name}>
                {name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        ) : null}
      </div>
      <DndContext
        id="board"
        sensors={sensors}
        collisionDetection={under}
        onDragEnd={drop}
      >
        <div className="flex min-h-[60vh] items-stretch gap-3 overflow-x-auto pb-2">
          {COLUMNS.map((column) => {
            const here = shown
              .filter((x) => columnOf(x) === column)
              .sort((a, b) => rank(b) - rank(a))
            return (
              <Lane key={column} column={column} count={here.length}>
                {here.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    role={titled(task.role)}
                    waitsFor={tasks
                      .filter((x) => task.waits_for.includes(x.id))
                      .map((x) => x.title)
                      .join(", ")}
                    open={() => open(task.id)}
                    stop={() => void stop(task)}
                  />
                ))}
              </Lane>
            )
          })}
        </div>
      </DndContext>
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
